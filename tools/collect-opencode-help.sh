#!/bin/bash
# Save every help page of an OpenCode 2.x binary, for extract-opencode.py --help-dir.
# usage: tools/collect-opencode-help.sh <opencode-binary> <out-dir>
#
# Walks the SUBCOMMANDS lists level by level, running each level's pages in parallel. Only --help and
# --version are run, each with an empty environment, a throwaway HOME, no stdin and a 20 s limit.
set -u
BIN=$1; OUT=$2; mkdir -p "$OUT"
TMPHOME=$(mktemp -d); trap 'rm -rf "$TMPHOME"' EXIT

page() {  # page <file> <args...>
  local f=$1; shift
  env -i HOME="$TMPHOME" PATH=/usr/bin:/bin TERM=dumb NO_COLOR=1 OPENCODE_DISABLE_MODELS_FETCH=1 \
    perl -e 'alarm 20; exec @ARGV' "$BIN" "$@" < /dev/null 2>&1 | sed "s#$TMPHOME#<home>#g" > "$OUT/$f"
}
children() { sed -n '/^SUBCOMMANDS/,/^$/p' "$1" | awk 'NR>1 && NF {sub(/,$/, "", $1); print $1}'; }

page version.txt --version; page help.txt --help
level=$(children "$OUT/help.txt")
while [ -n "$level" ]; do   # each entry is a dash-free path joined with "/"
  for c in $level; do page "cmd-${c//\//-}.txt" ${c//\// } --help & done; wait
  next=""
  for c in $level; do for s in $(children "$OUT/cmd-${c//\//-}.txt"); do next="$next $c/$s"; done; done
  level=$next
done
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') help pages"
