#!/bin/sh
# Runs every test suite; exits non-zero if any fails.
cd "$(dirname "$0")" || exit 1
rc=0
for t in test_tasks.py test_variants.py test_parsers.py test_env_edges.py test_fuzz.py; do
  python3 "$t" > /tmp/edrift_test_out.txt 2>&1 || rc=1
  printf '%-20s %s\n' "$t" "$(tail -1 /tmp/edrift_test_out.txt)"
done
exit $rc
