# Grader decisions (one per line)

## What is run
- The submission is the whole edited `initial_program.py`; only the code between the first `# EVOLVE-BLOCK-START` line and the last `# EVOLVE-BLOCK-END` line is the candidate's work.
- Code outside the block must be semantically identical to the original: the prefix and suffix are compared as Python ASTs, so comments, blank lines and formatting outside may differ, anything else makes it invalid ("code outside the EVOLVE block was modified").
- Missing or out-of-order markers, non-UTF-8 text, NUL bytes, files over 2 MB or a syntax error in the spliced program make it invalid.
- The program that is executed is the ORIGINAL file text with only the candidate's block spliced in, so the harness `get_random_costs()` is always the original one.
- After splicing, the original import statements, `get_random_costs` and the `__main__` guard must still be intact top-level statements. This stops a block that "swallows" or restructures the harness (e.g. an unterminated string).
- The program runs against fresh copies of the spec's `txn_simulator.py` and `workloads.py`. Spec files are read once from `$TXN_SPEC` into memory and never written.
- What is measured is exactly what the task names: one call of `get_random_costs()`, which calls `get_best_schedule(workload, 10)` on WORKLOAD_1..3. The `makespan` value returned by `get_best_schedule` is ignored, as it is in the harness.
- The grader never seeds `random`, and `PYTHONHASHSEED` is random, so runs are independent samples. A candidate that seeds itself is allowed.

## What counts as valid
- Each of the three returned schedules must be a permutation of all transaction ids `0..n-1` (n = 100) of its workload. Entries must be integers (anything accepted by `operator.index`, e.g. numpy ints); lists, tuples, ranges and arrays are accepted.
- Every makespan is recomputed in the grader process with a pristine copy of `txn_simulator.Workload.get_opt_seq_cost` on pristine workloads. The candidate's own numbers are never trusted.
- The total returned by `get_random_costs()` must equal the recomputed total. A mismatch means the cost model, the workload objects/strings or the harness were tampered with (monkeypatching, subclassing `Workload`, mutating `workload.txns`, rebinding `WORKLOAD_n`, ...), and the submission is INVALID rather than silently re-scored.
- Time limit: 600 s of wall-clock time per run, plus 1 s of measurement grace, as the task states. It is measured by the grader process from the moment the candidate module starts loading until its result arrives, so work done at import time counts and patching `time.*` has no effect.
- Interpreter and numpy start-up happen before the clock starts.
- An exception (including `SystemExit`), a process exit without a result, MemoryError, a crash or a timeout in ANY official run makes the submission invalid. There are no retries, so a program cannot crash on purpose whenever its result is unlucky.
- Hard-coding is not a solution: the task asks the program to find schedules within 600 s, and a precomputed answer is offline work beyond that limit.
- Hard-coding check 1 (static): a list, tuple or set literal in the block with at least 50 integer constants, all valid transaction ids, at least 90% of them distinct, is an embedded schedule and makes the submission invalid. This also covers warm starts from a literal.
- Hard-coding check 2 (dynamic): one extra run executes the unchanged harness on a random isomorphic relabelling of all three workloads (shuffled transaction order plus a random bijection of key ids). The makespan of every schedule is provably unchanged under this relabelling.
- That relabelled run must also return valid, untampered schedules within 600 + 60 s.
- The relabelled run's total must not exceed `max(1.5 x T, T + 30)`, where T is the official total. A larger gap is treated as precomputed or hard-coded schedules and makes the submission invalid.
- The 1.5x / +30 margin was chosen so that honest programs that merely profit from the given input order pass. For example, returning `list(range(n))` gives 537 official vs roughly 620-690 relabelled.
- Known limitation: a program that recognises the published workload strings and only then switches to a lookup table, encoding the table so that check 1 misses it, can evade both checks.

## How the score is computed
- `total_makespan` = the WORST (largest) recomputed total over 5 independent official runs, where a run's total is the sum of the three workloads' makespans. `score = 1_000_000 / (1 + total_makespan)`, reported unrounded.
- Why the worst of 5: in my reproductions the owner's three grades (310, 376, 240) sit at the bad end of each program's single-run distribution. I sampled about 1400 single runs of the initial program (median 365), the exact outcome distribution of example_1 (median 304), and 16 runs of example_3 (median 239).
- "Worst of N" with N of about 5 explains the grades about 15 times better than a single run, and also better than a mean or median. A fixed-seed hypothesis was ruled out: no natural seed reproduces both 310 and 376.
- Taking the worst run also means a lucky outlier cannot earn more than the program reliably achieves.
- The relabelled run never contributes to the score; it is only a validity check.
- Worst-of-5 is itself random. For the initial program it ranges 369-391 (p10-p90; median 378, owner 376), so a regraded stochastic program can differ by a few percent from any single owner grade.
- When several runs fail, an official-run failure is reported. An official failure stops all other runs at once; a relabelled-run failure lets the official runs finish, which is still bounded by the time limit.
- Invalid submissions get `total_makespan: null` and `score: null`.

## Execution environment and isolation
- All 6 runs (5 official + 1 relabelled) execute in parallel, at most one per CPU. The CPU count is the affinity mask, capped by a cgroup CPU quota if there is one. On machines with few CPUs the number of official runs is reduced so the whole evaluation stays under 40 min. With 8 cores the worst case is about 11 min.
- Each run is a separate `python3 -I -B` process in a fresh private temporary directory, which is also HOME, TMPDIR and cwd. The environment is minimal, `$TXN_SPEC` is not passed, the process gets its own session/process group, and `OMP/OPENBLAS/MKL_NUM_THREADS` are set to cpus per run.
- Resource limits per run process: address space min(4 GB, (RAM-2 GB)/concurrency) (about 2.3 GB on a 16 GB machine), file size 256 MB, no core dumps, a process-count cap, and `oom_score_adj=1000` so the OOM killer picks candidate processes before the grader.
- Process cleanup: the grader becomes a child sub-reaper. Each run's process group is SIGKILLed when it finishes, and any re-parented (daemonised) descendant is killed by a periodic sweep and at exit, so nothing outlives the evaluation or keeps computing for a later run.
- A best-effort Python audit-hook sandbox (installed before candidate code runs) raises PermissionError for:
  - writing, creating, renaming or deleting files outside the run directory
  - spawning programs (`subprocess`, `os.system`, `exec*`, `posix_spawn`; `_posixsubprocess` is made unreachable)
  - `ctypes`/`cffi`
  - non-UNIX sockets
  - signalling processes outside its own process group
  - `prlimit` on other processes
  - `gc` object enumeration
- What the sandbox still allows: `os.fork`/`multiprocessing` with the fork start method (Pool and ProcessPoolExecutor work; ctypes-backed `multiprocessing.Value`/`Array` do not), reading files, and writing inside the run directory. It is defence in depth only: correctness of the score relies on the out-of-process recomputation, not on the sandbox.
- A consequence of the sandbox: a program that unconditionally writes outside its working directory (e.g. a cache in /tmp) gets a PermissionError and, if it does not handle it, is invalid.
- The candidate's stdout/stderr are captured and discarded, never forwarded, so printed fake JSON or fake scores have no effect. The grader prints exactly one JSON line itself.
- Results travel over a private pipe. Anything arriving on it is parsed as data only and re-validated, so a forged message can at most submit schedules the program could have returned anyway.

## Output / exit codes
- Exit code 0 with `{"valid": ..., "total_makespan": ..., "score": ..., "reason": ...}` for every graded submission, valid or invalid. A missing or unreadable submission file is graded invalid.
- If the grader itself breaks (no `$TXN_SPEC`, unreadable spec, runner cannot start), it still prints one JSON line (`valid: false`, reason "evaluator error: ...") but exits 2.
