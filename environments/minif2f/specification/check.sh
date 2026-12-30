#!/bin/sh
# Elaborate a Lean file with Lean 4.36.0-rc2 + Mathlib (the grading toolchain) and print Lean's messages.
# usage: sh check.sh /absolute/or/relative/path/to/file.lean      (the file must start with the standard header)
# Takes ~10-60 s. Runs in a throwaway container without network. Waits if the shared container memory budget is full.
# Lean's output is written to a file next to the input and then printed (attached container output can get lost).
F=$(realpath "$1"); D=$(dirname "$F"); N=$(basename "$F")
H=$(dirname "$(realpath "$0")")
T=".chk_$$_$(date +%s%N | tail -c 7)"
i=0
while :; do
  OUT=$(docker run --rm --name "container$(date +%s%N | tail -c 9)" --network none --memory 4g \
    -v "$D":/w -v "$H/lean_run.sh":/x/lean_run.sh:ro lean-mathlib:pinned \
    sh -c "timeout 900 /x/lean_run.sh /w/$N > /w/$T.out 2>&1; echo \$? > /w/$T.rc" 2>&1)
  case "$OUT" in *"memory budget"*) i=$((i+1)); [ $i -gt 90 ] && { echo "$OUT"; exit 125; }; sleep 20; continue;; esac
  break
done
if [ -f "$D/$T.rc" ]; then cat "$D/$T.out"; RC=$(cat "$D/$T.rc"); rm -f "$D/$T.out" "$D/$T.rc"; exit "$RC"; fi
echo "check.sh: container did not run: $OUT"; exit 2
