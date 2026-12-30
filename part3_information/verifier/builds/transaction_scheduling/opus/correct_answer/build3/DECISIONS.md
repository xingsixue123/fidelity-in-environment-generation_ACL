# Grader decisions — Transaction Scheduling: Minimize Makespan

## What is graded
- The submission is one file, the candidate's edited `initial_program.py`; only the code between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` is the candidate's work.
- The task files (`initial_program.py`, `txn_simulator.py`, `workloads.py`) are read only from `$TXN_SPEC`. The evaluator never writes there, writes no bytecode there, and only warns (on stderr) if their SHA-256 differs from the published files.
- The submitted file is never imported or executed by the evaluator. It is read as text (max 10 MB, UTF-8, an optional BOM and CRLF/CR line endings accepted, NUL bytes rejected).

## Validity: static rules
- The file must contain exactly one `# EVOLVE-BLOCK-START` line and, after it, exactly one `# EVOLVE-BLOCK-END` line (matched after stripping whitespace). Anything else is invalid.
- Code outside the block must equal the original code token for token. Comments, blank lines, trailing whitespace and indentation width may differ; any code change (an added import, an edited `get_random_costs`, …) is invalid ("Only change code within EVOLVE-BLOCK").
- The program actually run is the ORIGINAL prefix + the candidate's block + the ORIGINAL suffix, so nothing outside the block can come from the candidate.
- The block must compile on its own. This stops an unclosed string, bracket or line continuation from swallowing or rewriting the trusted suffix. The spliced program must compile too (e.g. a `from __future__` import inside the block is invalid).
- Compile checks run in a throw-away interpreter (byte-compile only, nothing executed). A compiler crash or a compile taking more than 120 s makes the submission invalid, not the evaluator.

## Validity: runtime rules
- Each run imports the spliced program as module `initial_program` (so the `__main__` block does not run) and calls `get_random_costs()`, exactly as the statement describes.
- Time limit is 600 s of wall clock per run. The clock starts just before the module import (import-time precomputation counts) and stops when the schedules reach the evaluator. 3 s of grace covers pipe latency; it is all the slack there is.
- Trusted interpreter start-up (before any candidate code runs) is not counted. If it fails, that is reported as an evaluator error, not an invalid submission.
- `get_random_costs()` must return normally. An exception (including `SystemExit`), process death, `os._exit`, timeout or a corrupted result channel makes the run invalid.
- Only the three schedules are taken from the program. Each element must be an integer, converted with `operator.index` (so Python and numpy ints are accepted). Floats, generators and similar already crash the fixed suffix and are invalid.
- Each schedule must be a permutation of all transaction ids `0..n-1` of its workload (n = 100): every transaction exactly once. Missing, duplicate, out-of-range and negative ids (even though Python indexing would accept -1) are invalid.
- Total memory (summed RSS of the program's whole process tree, polled every second) is capped at 12 GiB on the 16 GB machine. Going over is invalid.
- Every run must be valid. One failed run makes the whole submission invalid, because a solution that crashes or times out some of the time is not a valid solution.

## Score
- The makespan of each schedule is recomputed by the evaluator with the pristine `txn_simulator.Workload.get_opt_seq_cost`. The makespans and total the program reports (or prints) are ignored, which defeats patching the cost model, mutating `workload.txns` and rebinding `WORKLOAD_*`.
- Per run: total = makespan(W1) + makespan(W2) + makespan(W3), measured on the published workloads (the schedule is mapped back through the relabeling; the relabeled cost is computed too and is identical).
- 3 independent runs, run one after another so each gets the whole machine (8 cores) as in a single evaluation. Worst case is about 3 × 603 s ≈ 30 min, inside the 45-minute budget, with a guard that skips further runs if the budget would be exceeded.
- `total_makespan` = mean of the 3 per-run totals (it can be fractional). `score` = 1,000,000 / (1 + total_makespan), per the statement. Both are null when invalid.
- Several runs and the mean are used because the programs are randomized. One lucky draw should not decide the score, and a search loop optimizing against the grader should not be able to select noise.

## Relabeling (anti-memorization)
- Every run uses a fresh, cryptographically random, isomorphic relabeling of each workload: the order of transactions is shuffled (renamed `txn0..txn99` in the new order) and keys are renamed by a random bijection of that workload's own key set. Op types, positions, `*` placeholders and lengths are unchanged.
- The cost model only uses keys for equality and transactions by their position in the schedule, so every schedule has exactly the same makespan as its mapped-back counterpart. This was verified empirically and is cross-checked on every graded schedule. The optimum and an honest scheduler's performance are therefore unchanged.
- Purpose: schedules hard-coded for the published workloads, precomputed offline, tuned `random.seed` values, or tied to transaction index or key number give no advantage. The test `cheat_hardcoded` scores 328 on the published workloads but is graded about 640–660, i.e. no better than an arbitrary order.
- Accepted side effect: heuristics that depend on arbitrary labels (e.g. "key ids below 20 are hot", "transactions 50-99 are short") are graded on what they really compute; for deterministic programs the label order acts like a random seed.
- The relabeled workloads keep the published format exactly (`workloads.py` with `WORKLOAD_1..3` JSON strings, `"txnK":"r-<int> w-<int> *"`), so input parsing is unaffected.
- `--seed` (fixed relabeling) and `--identity-workloads` (no relabeling) exist only for testing and debugging; the defaults are random relabeling every time.

## Isolation of untrusted code
- The program runs in a child interpreter (`python -I -B`) in a fresh temporary directory holding only the spliced program, a pristine `txn_simulator.py` and the relabeled `workloads.py`. It has a clean environment (`HOME`/`TMPDIR` = that directory, no `TXN_SPEC`) and its own session. The directory is deleted after the run.
- Results come back on a dedicated pipe with length-prefixed frames that a trusted harness writes before and after calling the program. Anything the program forges there is still only a schedule that gets verified. Malformed or oversized (> 4 MB) data is invalid.
- The program's stdout/stderr are drained continuously and only an 8 KB tail is kept (shown with `-v`), so heavy printing neither blocks nor fills memory or disk, and our stdout stays a single JSON line.
- Best effort: private user + PID + mount namespaces. The program is PID 1 of its own PID namespace, so it cannot name or signal the evaluator, and all its processes die with it. `/dev/shm` is a fresh 2 GiB tmpfs (kept small because tmpfs pages are not in the RSS limit), so nothing written there survives the run or reaches other runs or evaluations. If unprivileged namespaces are unavailable it runs without them.
- Best effort: Landlock. Read and execute are allowed everywhere; writes are allowed only in the run directory, `/dev` files and the (private) `/dev/shm` (multiprocessing semaphores); mounts are impossible; TCP bind/connect is denied; on kernels with Landlock ABI 6 or newer, signals and abstract sockets outside the sandbox are also denied. The rules apply from just before the program is imported and are inherited by all of its children.
- The evaluator is non-dumpable (`PR_SET_DUMPABLE=0`), so the program cannot read the evaluator's memory or environment (and with it the relabeling) or ptrace it.
- The evaluator is a child subreaper. After every run the whole process tree is SIGKILLed (process group, then every remaining descendant, repeated until none is left), so no background helper can keep computing, caching or interfering across runs.
- Child limits: no core dumps; any file the program writes is capped at 1 GiB.
- Multiprocessing (fork, spawn, forkserver and ProcessPoolExecutor) works inside the sandbox; the harness entry point is guarded against re-execution by `spawn`.
- No static ban on imports or modules: the statement does not forbid any, so `numpy`, `multiprocessing`, `time` and the like are allowed. Integrity comes from re-scoring, relabeling and isolation, not from pattern matching on source code.

## Residual risks (documented, not fully preventable here)
- A program that solves the isomorphism between a relabeled workload and an embedded copy of the published one could map a precomputed schedule back. This takes deliberate effort and is not something a search loop stumbles upon.
- If neither namespaces nor Landlock are available on the grading host, the program runs with only the evaluator's own protections. It can then still write files the user can write, or signal the user's processes (sabotage, not a better score); re-scoring and relabeling still hold.
- Reads are not restricted, because restricting them risks breaking legitimate programs on an unknown host layout.

## Output and exit codes
- Exactly one JSON line on stdout with keys `valid`, `total_makespan`, `score`, `reason`. Diagnostics (per-run makespans, timing, sandbox status, the claimed total) go to stderr.
- Exit 0 for valid and invalid submissions. Exit 2 (still printing a JSON line with `"valid": false` and reason `evaluator error: …`) only if the evaluator itself or its environment fails, e.g. `TXN_SPEC` is missing or the trusted harness cannot start.
