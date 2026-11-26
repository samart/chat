#!/usr/bin/env python3
"""Scrub local identity out of recorded runs before they are committed, or check that none is left.

Usage: python3 -I tools/scrub-run.py [--check] PATH...

Works out what to remove from the machine it runs on, so no personal value is ever written
into this repository:
  - the home directory and the login name (also inside ~/.claude/projects/-Users-<name>-... folder names)
  - the git user.email
  - other projects' encoded folder names under ~/.claude/projects, replaced with "other-project"
  - extra terms from SCRUB_EXTRA (comma-separated), e.g. other project or company names

Without --check, rewrites matching text files in place and prints a summary.
With --check, changes nothing, prints each remaining hit and exits 1 if any were found.
Binary files and symlinks are skipped (symlinks under runs/ are gitignored).
"""
import getpass, os, re, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def git_email():
    try:
        return subprocess.run(["git", "config", "user.email"], capture_output=True, text=True,
                              cwd=REPO).stdout.strip()
    except OSError:
        return ""


def encode(p):  # how Claude Code names a project folder under ~/.claude/projects
    return re.sub(r"[^A-Za-z0-9]", "-", str(p))


home = Path.home()
user = getpass.getuser()
email = git_email()
extra = [t.strip() for t in os.environ.get("SCRUB_EXTRA", "").split(",") if t.strip()]
safe_home = str(home.parent / "user")                      # /Users/user
self_enc = encode(REPO).replace(encode(home), encode(safe_home), 1)

word = lambda s: r"(?<![A-Za-z0-9])" + re.escape(s) + r"(?![A-Za-z0-9])"
rules = [(re.compile(re.escape(str(home))), safe_home)]
if email:
    rules.append((re.compile(re.escape(email), re.I), "user@example.com"))
if user and user != "user":
    rules.append((re.compile(word(user)), "user"))
# Other projects' encoded folder names (after the login name became "user").
other = re.compile(re.escape(encode(safe_home)) + r"-[A-Za-z0-9-]+")
for t in extra:
    rules.append((re.compile(word(t), re.I), "other-project"))

check_terms = [str(home)] + ([email] if email else []) + ([user] if user != "user" else []) + extra
check_re = re.compile("|".join(word(t) if t != str(home) else re.escape(t) for t in check_terms), re.I)


def scrub_text(s):
    for rx, rep in rules:
        s = rx.sub(rep, s)
    keep = lambda m: m.group(0).startswith(self_enc) or "other-project" in m.group(0)
    return other.sub(lambda m: m.group(0) if keep(m) else encode(safe_home) + "-other-project", s)


def files(paths):
    found = []
    for p in map(Path, paths):
        if p.is_symlink():
            continue
        if p.is_dir():
            found += [f for f in sorted(p.rglob("*")) if f.is_file() and not f.is_symlink()]
        elif p.is_file():
            found.append(p)
    # Skip what git ignores (hermetic config/, cwd/, home/ folders): it is never committed.
    ignored = set()
    if found and (REPO / ".git").exists():
        r = subprocess.run(["git", "check-ignore", "--stdin", "-z"], cwd=REPO, capture_output=True,
                           input=b"\0".join(str(f.resolve()).encode() for f in found))
        ignored = {Path(x.decode()).resolve() for x in r.stdout.split(b"\0") if x}
    return [f for f in found if f.resolve() not in ignored]


def read_text(f):
    b = f.read_bytes()
    if b"\0" in b[:8192]:
        return None
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return None


def main(argv):
    check = "--check" in argv
    paths = [a for a in argv if a != "--check"]
    if not paths:
        print(__doc__, file=sys.stderr)
        return 2
    changed = hits = 0
    for f in files(paths):
        s = read_text(f)
        if s is None:
            continue
        if check:
            for n, line in enumerate(s.splitlines(), 1):
                leftover = check_re.search(line) or (other.search(line) and not all(
                    m.group(0).startswith(self_enc) or "other-project" in m.group(0)
                    for m in other.finditer(line)))
                if leftover:
                    hits += 1
                    print(f"{f}:{n}: identity text remains", file=sys.stderr)
        else:
            t = scrub_text(s)
            if t != s:
                f.write_text(t, encoding="utf-8")
                changed += 1
    if check:
        print(f"check: {hits} hit(s)")
        return 1 if hits else 0
    print(f"scrubbed {changed} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
