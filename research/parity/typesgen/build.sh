#!/bin/sh
# Writes claude-cli-go/wire/types.go from the SDK's sdk.d.ts. SDK packages are not
# committed: unpack them into reference/sdk-pkgs/v<version>/package/ first (see README).
# STEPS are the tracked SDKs between the base (0.3.311) and NEW, oldest first; they
# only narrow the "since" markers.
set -e
W=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$W/../../.." && pwd)
PKGS=$ROOT/reference/sdk-pkgs
OUT=${OUT:-$ROOT/claude-cli-go/wire/types.go}
NEW=0.3.353
STEPS="0.3.325 0.3.326 0.3.331 0.3.332"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cd "$W"
gen() { v=$1 log=$2; shift 2; node gen.mjs "$ROOT/tools/ts" "$PKGS/v0.3.311/package/sdk.d.ts" "$PKGS/v$v/package/sdk.d.ts" extern.d.ts "$log" "$v" "$@"; }
LOGS=
for v in $STEPS; do gen "$v" "$T/$v.json" > /dev/null & LOGS="$LOGS $v=$T/$v.json"; done
wait
gen "$NEW" since.json $LOGS > types_gen.go
{ cat prelude.go.txt; sed -e '1,/^import "encoding\/json"$/d' types_gen.go; } | sed 's/^package claude$/package wire/' > "$T/types.go"
gofmt "$T/types.go" > "$OUT"
cd "$(dirname "$OUT")" && go vet .
