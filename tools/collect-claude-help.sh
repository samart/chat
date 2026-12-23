#!/bin/bash
# Save every `claude` help page (top level, subcommands and their subcommands).
# usage: tools/collect-claude-help.sh <claude binary> <out dir>
# Hermetic: throwaway HOME, empty environment, only --help. Refuses to write into a folder that already has pages.
set -u
B=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); O=$2
[ -e "$O/claude.txt" ] && { echo "refusing: $O already has help pages" >&2; exit 2; }
H=$(mktemp -d); mkdir -p "$O"
h() { env -i HOME="$H" PATH=/usr/bin:/bin DISABLE_AUTOUPDATER=1 perl -e 'alarm 20; exec @ARGV' "$B" "$@" --help </dev/null 2>&1; }
subs() { awk '/^Commands:/{f=1;next} /^[A-Z]/{f=0} f' "$1" | /usr/bin/grep -oE '^  [a-z][a-z-]+' | tr -d ' ' | /usr/bin/grep -v '^help$'; }
h > "$O/claude.txt"
for c in $(subs "$O/claude.txt"); do
  ( h "$c" > "$O/claude-$c.txt"; for d in $(subs "$O/claude-$c.txt"); do h "$c" "$d" > "$O/claude-$c-$d.txt"; done ) &
done
wait; rm -rf "$H"; echo "$(ls "$O" | wc -l | tr -d ' ') pages"
