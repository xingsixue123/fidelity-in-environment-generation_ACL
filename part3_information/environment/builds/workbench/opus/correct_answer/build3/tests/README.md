Self-tests (run from the deliverable directory):

    python3 tests/run_ref.py      # the 60 reference solutions replayed through Env -> all PASS
    python3 tests/test_cases.py   # 94 hand-written good/bad variants -> expected PASS/FAIL
    python3 tests/fuzz_env.py     # 30k random tool calls -> never raises, always well-formed
