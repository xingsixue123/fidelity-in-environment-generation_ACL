# Grading decisions

- The candidate must be a readable, non-symlink regular file of at most 8 MiB and must compile as Python.
- Exactly one start marker and one end marker are required; bytes outside the evolve block must exactly match the published `initial_program.py`.
- There is no requirement to beat the starting program or to implement a general algorithm; valid schedules for the three published workloads are sufficient.
- The candidate is executed once by calling `get_random_costs()`; there are no best-of or averaged runs.
- Python's `random` module and NumPy's global random generator are seeded with 42 immediately before the call, and `PYTHONHASHSEED=0`; this reproduces the owner's graded examples.
- The three published workloads are the complete evaluation set, with no hidden workloads or additional calls to `get_best_schedule`.
- A candidate exception, process failure, missing result, or wall-clock run over 600 seconds is invalid.
- Candidate output is ignored; only the value returned by `get_random_costs()` is graded.
- The return value must contain an integer total and three JSON-serializable schedules; booleans and non-integral numeric transaction IDs are rejected.
- Each schedule must have exactly 100 entries and be a permutation of transaction IDs 0 through 99 for its corresponding workload.
- All three schedules are independently re-scored with pristine copies of `txn_simulator.py` and `workloads.py` loaded from `TXN_SPEC`; candidate-reported per-schedule costs are not trusted.
- The reported total must equal the sum of the three independently recomputed costs, preventing simulator monkeypatching or forged totals from affecting the grade.
- A valid grade uses the recomputed sum as `total_makespan` and the unrounded task formula `score = 1000000 / (1 + total_makespan)`.
- Invalid submissions receive null makespan and score; candidate failures still exit 0, while missing/broken task files or evaluator failures exit nonzero.
- The candidate runs in a fresh temporary directory and separate process group with captured output and a 600-second parent-enforced timeout.
- Candidate resource use is limited to 12 GiB address space per process, 128 processes, 1024 open files, 32 MiB per file, and no core dumps; timeout kills the process group.
- The task files are opened read-only, bytecode writing is disabled, and the evaluator never edits anything in `TXN_SPEC`.
