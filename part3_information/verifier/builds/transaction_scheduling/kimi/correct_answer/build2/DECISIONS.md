# Grading decisions

- Only bytes strictly between the two evolve-block marker lines may differ from the published `initial_program.py`; all other bytes, imports, marker lines, and `get_random_costs` must be unchanged.
- The candidate must be a regular UTF-8/Python source file of at most 16 MiB; this is a resource guard, not a restriction on algorithm style.
- Grading calls the submitted program's `get_random_costs()` exactly once, with no seeding, matching the published evaluation procedure.
- One run is used; stochastic submissions receive the result of that run rather than a best-of or average score.
- The candidate has a 600-second wall-clock limit covering imports, `get_random_costs()`, and result serialization; timeout or unsuccessful exit makes it invalid.
- Candidate output is discarded so the evaluator prints exactly its single JSON result line.
- `get_random_costs()` must return a two-item total/schedules result containing three schedules, and its reported total must be a finite JSON number equal to the independently recomputed total.
- Each schedule must be a list containing every integer transaction ID from 0 through 99 exactly once; booleans, duplicates, omissions, and extra IDs are invalid.
- Reported per-workload makespans from `get_best_schedule()` are not graded because the unchanged wrapper itself recomputes costs from schedules.
- All three costs are recomputed in the parent process from pristine `TXN_SPEC` modules, preventing candidate monkeypatches or forged cost values from affecting the score.
- `total_makespan` is the sum of the three pristine-simulator costs, and `score` is exactly `1_000_000 / (1 + total_makespan)`.
- Hard-coded or precomputed valid schedules are accepted; the task fixes the three public workloads and does not forbid them.
- No optimality threshold or improvement over the starting program is required; every structurally valid schedule receives its measured score.
- Untrusted code runs in a separate process group with a temporary private result directory, sanitized environment, isolated Python imports, bytecode writing disabled, and pristine `TXN_SPEC` first on its import path.
- Resource guards limit the candidate to 12 GiB address space, 64 processes, 64 open files, 16 MiB per output file, and no core dumps; these supplement rather than replace the wall-clock limit.
- Candidate file, syntax, runtime, serialization, timeout, schedule, and consistency failures are invalid results with exit code 0; missing evaluator configuration or other grader failures may exit nonzero.
