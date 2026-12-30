# Grading Decisions

- The submission must be a UTF-8 file of at most 16 MiB with exactly one evolve block; every byte outside the two markers must match the published `initial_program.py`.
- Only the three public workloads are graded, in their published order, and hard-coded or otherwise workload-specific schedules are allowed.
- `get_random_costs()` is executed exactly once, with Python's hash seed, `random`, and NumPy's legacy random generator seeded to zero; there is no best-of or averaging across runs.
- The 600-second wall-clock limit covers candidate-module import, initialization, and the `get_random_costs()` call, with a five-second outer grace period solely for enforcement.
- Candidate code runs in a separate process and process group with a fresh temporary working directory; its output is discarded and its process group is killed before trusted scoring begins.
- Candidate resource limits are 1 GiB of address space, eight processes, 256 open files, 1 MiB per file, no core dumps, and the 600-second CPU limit.
- Candidate file writes and filesystem mutations are restricted by an audit hook to its temporary directory; network operations, new-program execution, foreign-function access, and signals outside its process group are denied.
- The original simulator and workloads are loaded directly from `TXN_SPEC` in both processes, bytecode writing is disabled, and the evaluator never writes to the specification directory.
- The return value must be `(reported_total, schedules)` with a nonnegative integer total and exactly three schedules; integer-valued real totals are accepted, but booleans are not transaction IDs or totals.
- Each schedule must contain exactly the integer IDs `0` through `99`, once each; extra, missing, duplicate, out-of-range, and non-integer entries are invalid.
- All three makespans are independently recomputed in the parent with fresh, trusted `Workload` instances and the original `get_opt_seq_cost` implementation.
- Candidate-reported per-schedule makespans have no effect, and the returned grand total must exactly equal the sum of the three trusted recomputed makespans.
- `total_makespan` is that recomputed sum and `score` is `1000000.0 / (1.0 + total_makespan)`; invalid submissions receive null for both fields.
- Syntax errors, exceptions, abnormal exits, timeouts, malformed returns, resource-limit failures, and result-protocol tampering are submission failures rather than evaluator failures.
- The parent prints exactly one JSON line, suppresses candidate stdout/stderr, and exits zero for both valid and invalid submissions; missing evaluator prerequisites such as `TXN_SPEC` are evaluator errors.
- No additional style, algorithm, import-within-the-block, determinism, or generality requirements are imposed beyond the sandbox restrictions above.
