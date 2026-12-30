# Grading decisions

- Everything outside `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` must be byte-for-byte identical to the published `initial_program.py`, including the unique marker lines themselves.
- Any syntactically valid Python is allowed inside the evolve block, including imports and helper definitions; no algorithm-specific restrictions or hardcoded-schedule ban are imposed.
- The candidate is run once in a fresh Python process; module import, `get_random_costs()`, result serialization, and interpreter shutdown share one 600-second wall-clock limit.
- Randomness is not seeded and there are no reruns or best-of runs, so a stochastic candidate is graded on its single completed run.
- `get_random_costs()` must return a two-item `(makespan, schedules)` result containing exactly three schedule iterables; the returned makespan itself is not trusted or used.
- Schedule entries may be Python or NumPy integer types, but booleans and non-integral values are rejected during normalization.
- Each schedule must have exactly 100 entries and be a permutation of `0` through `99`; duplicates, omissions, extra transactions, and out-of-range indices are invalid.
- All three makespans are independently recomputed in the parent process with fresh `Workload` instances from the pristine `txn_simulator.py` and pristine workload constants.
- `total_makespan` is the unweighted sum of the three independently recomputed integer costs, and `score` is exactly `1000000.0 / (1.0 + total_makespan)` as a JSON floating-point number.
- Candidate changes to simulator methods, workload objects, random state, or its own reported costs cannot alter grading because only plain normalized schedules cross the process boundary.
- Compilation failures, execution exceptions, abnormal process exits, timeouts, missing results, malformed returns, and invalid schedules all produce `valid: false` with null metrics and exit status 0.
- Candidate stdout and stderr are discarded; only the evaluator parent writes the required single JSON line to stdout.
- Candidate source is capped at 16 MiB and the normalized worker result at 4 MiB to bound parser and memory abuse; ordinary schedules are only a few KiB.
- Pristine simulator and workload sources are copied to a private temporary runtime directory, candidate sibling directories are not added to the import path, and bytecode writing is disabled so the read-only specification is never modified.
- Untrusted execution uses a separate process session, a 12 GiB address-space limit, a 64 MiB per-file limit, a 1024-descriptor limit, disabled core dumps, and process-group cleanup on every exit path; a candidate that kills its worker cannot bypass timeout or cleanup handling.
- The one 600-second run plus small fixed-size validation keeps normal evaluator completion well within the 45-minute per-submission allowance.
