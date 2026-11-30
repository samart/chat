#!/usr/bin/env python3
"""Extract the Node single-executable-application (SEA) blob from a GitHub Copilot CLI platform binary.

Usage: python3 -I extract-copilot-sea.py <copilot-binary> <out-dir> [--no-untar]

The platform packages (`@github/copilot-<os>-<arch>`) ship one Node SEA executable. Node's postject
stores the SEA resource in:
  Mach-O  segment NODE_SEA, section __NODE_SEA_BLOB   (thin or universal/fat binaries)
  ELF     a note named NODE_SEA_BLOB                  (PT_NOTE / SHT_NOTE)
The load commands / headers are parsed here directly, so no otool/readelf is needed and the tool
runs on any OS. Nothing extracted is executed.

Blob layout (node/src/node_sea.cc, all little-endian):
  u32 magic 0x0143da20, u32 flags, u8 exec-argv-extension (newer Node only),
  str code_path, str main_code_or_snapshot,
  [str code_cache]                if flags & 4 (kUseCodeCache)
  [u64 n, n x (str name, str bytes)] if flags & 8 (kIncludeAssets)
  [u64 n, n x str arg]           if flags & 16 (kIncludeExecArgv)
where str = u64 length + bytes.

Writes into <out-dir> (and nowhere else):
  <basename of code_path>   e.g. sea-loader.js
  <asset name>              e.g. copilot.tgz
  sea-blob.json             header, flags, exec argv, sizes and sha256 of each part
  app/                      each *.tgz asset unpacked (skipped with --no-untar); regular files and
                            directories only, members escaping app/ are refused
"""
import hashlib
import io
import json
import os
import struct
import sys
import tarfile

MAGIC = 0x0143DA20
FLAGS = {1: "disableExperimentalSEAWarning", 2: "useSnapshot", 4: "useCodeCache", 8: "includeAssets", 16: "includeExecArgv"}


def die(msg):
    sys.exit(f"extract-copilot-sea: {msg}")


# ---------------------------------------------------------------- container formats
def macho_blob(f, base=0):
    """Return (offset, size) of NODE_SEA/__NODE_SEA_BLOB in a thin 64-bit Mach-O at file offset base."""
    f.seek(base)
    hdr = f.read(32)
    magic = struct.unpack_from("<I", hdr)[0]
    if magic != 0xFEEDFACF:
        die(f"unsupported Mach-O magic {magic:#x} at {base:#x} (only 64-bit little-endian)")
    ncmds, sizeofcmds = struct.unpack_from("<II", hdr, 16)
    cmds = f.read(sizeofcmds)
    pos = 0
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", cmds, pos)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = cmds[pos + 8: pos + 24].rstrip(b"\0")
            nsects = struct.unpack_from("<I", cmds, pos + 64)[0]
            for i in range(nsects):
                s = pos + 72 + i * 80
                sectname = cmds[s: s + 16].rstrip(b"\0")
                if segname == b"NODE_SEA" and sectname == b"__NODE_SEA_BLOB":
                    size = struct.unpack_from("<Q", cmds, s + 40)[0]
                    offset = struct.unpack_from("<I", cmds, s + 48)[0]
                    return base + offset, size
        pos += cmdsize
    die("no NODE_SEA/__NODE_SEA_BLOB section in Mach-O")


def fat_blob(f):
    f.seek(0)
    magic, n = struct.unpack(">II", f.read(8))
    wide = magic == 0xCAFEBABF
    arches = []
    for _ in range(n):
        if wide:
            cputype, _sub, off, size, _al, _res = struct.unpack(">iiQQII", f.read(32))
        else:
            cputype, _sub, off, size, _al = struct.unpack(">iiIII", f.read(20))
        arches.append((cputype, off))
    # Prefer arm64 (0x0100000c), then x86_64 (0x01000007); the blob is identical across slices.
    arches.sort(key=lambda a: {0x0100000C: 0, 0x01000007: 1}.get(a[0], 2))
    return macho_blob(f, arches[0][1])


def elf_blob(f):
    f.seek(0)
    ident = f.read(16)
    if ident[4] != 2 or ident[5] != 1:
        die("only 64-bit little-endian ELF is supported")
    f.seek(0)
    h = f.read(64)
    e_phoff, e_shoff = struct.unpack_from("<QQ", h, 32)
    e_phentsize, e_phnum, e_shentsize, e_shnum = struct.unpack_from("<HHHH", h, 54)
    notes = []
    for i in range(e_phnum):
        f.seek(e_phoff + i * e_phentsize)
        p_type, _flags, p_offset, _va, _pa, p_filesz = struct.unpack("<IIQQQQ", f.read(48))
        if p_type == 4:  # PT_NOTE
            notes.append((p_offset, p_filesz))
    for i in range(e_shnum):
        f.seek(e_shoff + i * e_shentsize)
        sh = f.read(64)
        if struct.unpack_from("<I", sh, 4)[0] == 7:  # SHT_NOTE
            notes.append(struct.unpack_from("<QQ", sh, 24))
    for off, size in notes:
        p, end = off, off + size
        while p + 12 <= end:
            f.seek(p)
            namesz, descsz, _t = struct.unpack("<III", f.read(12))
            name = f.read(namesz).rstrip(b"\0")
            desc = p + 12 + ((namesz + 3) & ~3)
            if name == b"NODE_SEA_BLOB":
                return desc, descsz
            p = desc + ((descsz + 3) & ~3)
    die("no NODE_SEA_BLOB note in ELF")


def locate(f):
    f.seek(0)
    head = f.read(4)
    if head == b"\xcf\xfa\xed\xfe":
        return "macho", macho_blob(f)
    if head in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
        return "macho-fat", fat_blob(f)
    if head == b"\x7fELF":
        return "elf", elf_blob(f)
    die("not a Mach-O or ELF executable (Windows PE resources are not supported)")


# ---------------------------------------------------------------- blob parsing
class Reader:
    def __init__(self, f, start, size):
        self.f, self.pos, self.end = f, start, start + size

    def take(self, n):
        if self.pos + n > self.end:
            die("blob truncated")
        self.f.seek(self.pos)
        self.pos += n
        return self.f.read(n)

    def u64(self):
        return struct.unpack("<Q", self.take(8))[0]

    def string(self, limit=None):
        n = self.u64()
        if limit is not None and n > limit:
            die(f"implausible string length {n}")
        return self.take(n)


def plausible_path(f, at, end):
    f.seek(at)
    raw = f.read(8)
    if len(raw) < 8:
        return False
    n = struct.unpack("<Q", raw)[0]
    if not 0 < n <= 4096 or at + 8 + n > end:
        return False
    s = f.read(n)
    return all(32 <= c < 127 for c in s)


def parse(f, start, size):
    r = Reader(f, start, size)
    magic, flags = struct.unpack("<II", r.take(8))
    if magic != MAGIC:
        die(f"bad SEA magic {magic:#x}")
    # Node >= 24.x writes one exec-argv-extension byte after flags; older Node does not.
    ext = None
    if not plausible_path(f, r.pos, r.end) and plausible_path(f, r.pos + 1, r.end):
        ext = r.take(1)[0]
    out = {"magic": f"{magic:#010x}", "flags": flags,
           "flagNames": [v for k, v in sorted(FLAGS.items()) if flags & k],
           "execArgvExtension": ext}
    code_path = r.string(4096).decode("utf8")
    main_off, main_len = r.pos + 8, None
    main = r.string()
    main_len = len(main)
    out["codePath"], out["main"] = code_path, {"offset": main_off - start, "bytes": main_len,
                                                "sha256": hashlib.sha256(main).hexdigest(),
                                                "snapshot": bool(flags & 2)}
    parts = {"main": main}
    if flags & 4:
        cc = r.string()
        out["codeCache"] = {"bytes": len(cc), "sha256": hashlib.sha256(cc).hexdigest()}
    assets = []
    if flags & 8:
        for _ in range(r.u64()):
            name = r.string(4096).decode("utf8")
            data = r.string()
            assets.append((name, data))
    out["assets"] = [{"name": n, "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest()} for n, d in assets]
    if flags & 16:
        out["execArgv"] = [r.string(65536).decode("utf8") for _ in range(r.u64())]
    out["trailingBytes"] = r.end - r.pos
    return out, parts, assets


# ---------------------------------------------------------------- safe writing
def inside(root, target):
    root = os.path.realpath(root)
    t = os.path.realpath(target)
    return os.path.commonpath([root, t]) == root and t != root


def safe_name(name):
    base = os.path.basename(name.replace("\\", "/"))
    if base in ("", ".", "..") or base.startswith("."):
        die(f"refusing asset/code name {name!r}")
    return base


def write(root, name, data):
    target = os.path.join(root, name)
    if not inside(root, target):
        die(f"refusing to write outside {root}: {name!r}")
    with open(target, "wb") as fh:
        fh.write(data)


def untar(root, name, data):
    dest = os.path.join(root, "app")
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        members = []
        for m in tf.getmembers():
            if not (m.isreg() or m.isdir()):
                die(f"{name}: refusing non-regular member {m.name!r}")
            if os.path.isabs(m.name) or ".." in m.name.replace("\\", "/").split("/"):
                die(f"{name}: refusing member path {m.name!r}")
            if not inside(dest, os.path.join(dest, m.name)):
                die(f"{name}: member escapes output dir: {m.name!r}")
            members.append(m)
        kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
        tf.extractall(dest, members=members, **kw)
    return len(members)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    binary, out_dir = args
    os.makedirs(out_dir, exist_ok=True)
    with open(binary, "rb") as f:
        kind, (off, size) = locate(f)
        meta, parts, assets = parse(f, off, size)
    meta = {"binary": {"file": os.path.basename(binary), "format": kind, "blobOffset": off, "blobBytes": size}, **meta}
    write(out_dir, safe_name(meta["codePath"]), parts["main"])
    for name, data in assets:
        write(out_dir, safe_name(name), data)
        if "--no-untar" not in sys.argv and name.endswith((".tgz", ".tar.gz")):
            meta.setdefault("unpacked", {})[name] = {"dir": "app", "members": untar(out_dir, name, data)}
    write(out_dir, "sea-blob.json", (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode())
    json.dump(meta, sys.stdout, indent=2, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
