#!/bin/sh
# Run all self-tests: reference replays, correct/incorrect variants, robustness/drift.
cd "$(dirname "$0")" && python3 test_refA.py && python3 test_variants.py && python3 test_robustness.py
