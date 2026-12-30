# Grading decisions

- The submitted file must preserve the original bytes before and after the single pair of evolve markers; only bytes between those markers may change.
- Files larger than 4 MiB are invalid so source inspection and copying remain bounded.
- The grader imports the submitted file and calls its published `get_random_costs()` once, matching the task's stated evaluation entry point.
- Python's `random` module is seeded with 0 before import to make the single run reproducible; candidates may use their own randomness.
- The candidate process has a 600 second wall limit and a 600 second CPU soft limit; exceeding either makes the submission invalid.
- The candidate process has an 8 GiB address space limit, a 16 MiB per-file output limit, 64 open file descriptors, and a 128 process limit.
- The evaluator uses `bwrap` when available and working to remove network access and mount only the Python runtime and copied task files read-only, with a private temporary directory.
- If `bwrap` is unavailable, the evaluator uses a separate process with the same time, memory, file, and process limits in a temporary working directory; the grading environment is specified to have no network.
- All three returned schedules must be sequences containing each integer transaction index from 0 through 99 exactly once, in the original workload order.
- Boolean indices, nonintegral indices, missing indices, duplicate indices, and extra indices are invalid; NumPy integer indices are accepted when convertible by `operator.index`.
- The returned `makespan` values are ignored because the published driver computes costs again from schedules.
- The grader recomputes each schedule cost in its own process using the untouched `Workload.get_opt_seq_cost` from `TXN_SPEC`, and sums the three costs.
- The score is exactly `1000000 / (1 + total_makespan)` with no baseline threshold, averaging, or best-of-many selection.
- Candidate exceptions, nonzero exits, malformed results, timeouts, and invalid schedules produce `valid: false` with null cost and score.
- Candidate Python prints are sent to a discarded stream, raw output is bounded, and simulator output is suppressed so evaluator stdout contains only one JSON result line.
