#!/bin/bash
# Save every help page of a GitHub Copilot CLI binary, for extract-copilot.py --help-dir.
# usage: tools/collect-copilot-help.sh <copilot-binary> <out-dir>
#
# Runs the binary ONLY with --help / --version / `help <topic>`. Each run is hermetic:
# empty environment, a throwaway HOME, auto-update off, stdin from /dev/null, 20 s limit.
# No prompt is sent and nothing logs in.
set -u
BIN=$1; OUT=$2
mkdir -p "$OUT"
TMPHOME=$(mktemp -d)
trap 'rm -rf "$TMPHOME"' EXIT

run() {  # run <outfile> <args...>
  local f=$1; shift
  env -i HOME="$TMPHOME" PATH=/usr/bin:/bin TERM=dumb NO_COLOR=1 COLUMNS=100 \
      COPILOT_AUTO_UPDATE=false COPILOT_OFFLINE=true \
    perl -e 'alarm 20; exec @ARGV' "$BIN" "$@" < /dev/null > "$OUT/$f" 2>&1
}

run help.txt --help
run version.txt --version

# Subcommands and topics are read from the binary's own help output.
subs=$(sed -n '/^Commands:/,/^$/p' "$OUT/help.txt" | awk 'NR>1 && NF {print $1}')
for c in $subs; do run "cmd-$c.txt" "$c" --help; done

topics=$(sed -n '/^Help Topics:/,/^$/p' "$OUT/help.txt" | awk 'NR>1 && NF {print $1}')
for t in $topics; do run "topic-$t.txt" help "$t"; done

# One level of nested subcommands, e.g. `mcp add`, `plugin marketplace add`, `sandbox ca create`.
nested() {  # nested <prefix-for-file> <args...>
  local pre=$1; shift
  local f="$OUT/$pre.txt"
  [ -f "$f" ] || return 0
  for s in $(sed -n '/^Commands:/,/^$/p' "$f" | awk 'NR>1 && NF {print $1}' | /usr/bin/grep -v '^help$'); do
    run "sub-${pre#cmd-}-$s.txt" "$@" "$s" --help
  done
}
for c in $subs; do nested "cmd-$c" "$c"; done
for f in "$OUT"/sub-*.txt; do
  [ -f "$f" ] || continue
  if /usr/bin/grep -q '^Commands:' "$f"; then
    base=$(basename "$f" .txt); args=$(head -1 "$f" | sed -E 's/^Usage: copilot //; s/ <COMMAND>.*//; s/ \[OPTIONS\].*//')
    # shellcheck disable=SC2086
    for s in $(sed -n '/^Commands:/,/^$/p' "$f" | awk 'NR>1 && NF {print $1}' | /usr/bin/grep -v '^help$'); do
      run "${base}-$s.txt" $args "$s" --help
    done
  fi
done
echo "saved $(ls "$OUT" | wc -l | tr -d ' ') help pages to $OUT"
