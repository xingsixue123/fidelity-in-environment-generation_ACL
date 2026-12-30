#!/bin/sh
# Runs all self-tests (needs the spec directory for graded_examples.jsonl; override with SPEC_DIR=...).
cd "$(dirname "$0")"
for t in test_replay.py test_graded_examples.py test_scenarios.py test_tamper.py test_fuzz.py; do
  echo "== $t"; python3 "$t" | tail -n 3
done
