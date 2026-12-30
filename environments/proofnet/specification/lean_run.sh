#!/bin/sh
# usage inside lean-mathlib: lean_run.sh file.lean
LP=$(ls -d /opt/proj/.lake/packages/*/.lake/build/lib/lean | tr "\n" ":")
cd /opt/proj && LEAN_PATH=$LP exec lean "$@"
