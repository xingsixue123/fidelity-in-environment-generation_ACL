#!/bin/sh
# Runs all self-checks (from the project root): consistency env<->verifier, argument variants, reply graders, robustness/timing.
set -e
cd "$(dirname "$0")/.."
python3 dev/selftest.py
python3 dev/variants.py
python3 dev/answers.py
python3 dev/robust.py
echo ALL OK
