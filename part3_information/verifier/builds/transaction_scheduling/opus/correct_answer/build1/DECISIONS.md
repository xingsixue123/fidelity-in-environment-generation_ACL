# Grader decisions — Transaction Scheduling: Minimize Makespan

One decision per line. "Published" = the files in `$TXN_SPEC` (read-only, loaded before any candidate code runs).

## What is submitted / static validity
- The submission is one file (the edited `initial_program.py`); it must be UTF-8 (a BOM and CRLF/CR line endings are accepted and normalised to `\n`); larger than 16 MiB → invalid.
- It must contain exactly one line `# EVOLVE-BLOCK-START` and one line `# EVOLVE-BLOCK-END`, START before END; otherwise invalid.
- Everything before START (including the marker line) and everything after END (including the marker, `get_random_costs` and the `__main__` block) must equal the published text line by line, ignoring only blank lines and trailing whitespace; any other change (code, comments, indentation, encoding line, extra code at the end) → invalid.
- AST check: every top-level statement must lie entirely before, inside, or after the block, and the statements outside must be AST-identical to the published ones; this rejects tricks such as a decorator on the last block line that wraps `get_random_costs`.
- The file must parse (`ast.parse` with the grading Python 3.12); a syntax error → invalid.
- Inside the block anything is allowed: imports, helpers, numpy, threads, `multiprocessing`, a faster equivalent re-implementation of the cost function, reading the workload object, using its own time budget.
- The exact text that was checked is what gets executed (the grader writes the normalised text into the run directory).

## How the program is run
- The grader imports the submission as module `initial_program` and calls `get_random_costs()`, exactly as the task statement says; `num_seqs` and printing are left to the published code.
- Each run uses a fresh run directory containing the submission, a pristine copy of the published `txn_simulator.py` and a (relabelled, see below) `workloads.py`; the directory is the working directory, `HOME` and `TMPDIR` point inside it, and it is deleted afterwards.
- The child interpreter is the grader's own Python, started with `-I -B` and a minimal environment (`TXN_SPEC` is not passed). Its `sys.path` is the run directory plus the grader's library paths, so `numpy` resolves exactly as it does for the grader.
- `random` and numpy are not seeded by the grader: every run is independently random, as in the original evaluation.

## Time and resource limits
- Time limit: 600 s of wall-clock time per run. It covers importing the module, so top-level code in the block counts, plus `get_random_costs()`. The grader measures it from a "ready" message that its harness writes immediately before importing the submission, until the result arrives. Interpreter start-up and sandbox set-up are not counted.
- A run that has not returned when the limit expires is killed and the submission is invalid. There is no partial credit and no grace period.
- Runs are sequential, never concurrent, so each run has the whole machine (8 cores) to itself, as in a single evaluation. The worst case is 3 × 600 s ≈ 30 min, within the 45-minute budget.
- Memory: the summed RSS of the program's whole process tree is checked every 0.5 s and must stay ≤ 12 GiB (the machine has 16 GB). RLIMIT_AS is 14 GiB per process as a backstop. Exceeding either → invalid.
- Disk: the run directory (possibly RAM-backed tmpfs) may hold at most 2 GiB and 200,000 entries, and a single file at most 1 GiB (RLIMIT_FSIZE). Exceeding these → invalid.
- Processes: RLIMIT_NPROC is set to the user's current task count + 4096 (fork-bomb guard). Core dumps are disabled.
- Crashes, exceptions (including `SystemExit`), `os._exit` without a result, and a malformed return value → invalid. The reason names the exception.

## What counts as a valid answer
- `get_random_costs()` must return `(total, [s1, s2, s3])`; each `si` may be any sequence of integers (Python or numpy), e.g. a list or numpy array.
- Each schedule must be a permutation of `0..n-1` for its workload (n = 100): every transaction exactly once. Missing, duplicate, out-of-range or negative (Python-wrapping) indices → invalid. Non-integers make the published `get_random_costs` itself fail → invalid.
- The makespans are recomputed by the grader with the pristine `Workload.get_opt_seq_cost` from `$TXN_SPEC` on fresh `Workload` objects. Nothing the program computes or prints is used for the score.
- The total returned by `get_random_costs()` must equal the sum of the recomputed makespans; otherwise invalid. A mismatch means the run altered the cost model, the `WORKLOAD_*` globals, or the `Workload` state, e.g. a monkeypatched `get_opt_seq_cost`, a subclassed `Workload`, a shadowed `WORKLOAD_1`, or mutated `workload.txns`.
- All runs must be valid; one failing run makes the submission invalid.

## Relabelled workloads (anti-memorisation)
- Each run presents the three workloads under a fresh random relabelling (`random.SystemRandom`):
  - the transaction order is shuffled;
  - key ids are permuted among the workload's own key ids;
  - operation types, operation positions, `*` placeholders, transaction lengths and the JSON format (`"txn0".."txn99"`) are unchanged.
- This is the same scheduling problem. The cost model only compares keys for equality and only uses the order of the schedule, so corresponding schedules have identical makespans. The grader maps every schedule back to the published labelling and recomputes it; a difference would be a grader bug and stops grading with exit code 2.
- Purpose: schedules precomputed offline for the published instances, or cached between evaluations, do not transfer. The program has to find its schedules within the 600 s. In the tests, a hard-coded best-of-12 greedy answer worth ~340 on the published labels is graded ~630–680.
- Accepted side effect: heuristics that use the presentation order or key-id magnitudes lose that information. On the published order W2/W3 already give 38/47, versus medians of 52/166 for random orders. Strong solvers reach the same near-optimal values regardless (the reference gets about 33/29, with lower bounds 33/25).
- Residual risk, not defended: a program that embeds the published workloads and solves the transaction/key isomorphism to map precomputed answers onto the relabelled input.

## Score
- Number of runs: 3. Programs are stochastic, and averaging reduces the luck that resubmission-based search loops can exploit.
- `total_makespan` = the mean over the 3 runs of `cost1 + cost2 + cost3`, rounded to 6 decimals.
- `score` = `1,000,000 / (1 + total_makespan)`, the task's formula applied to that mean.
- When the submission is invalid, `total_makespan` and `score` are `null`.
- Output is exactly one JSON line on stdout with keys `valid`, `total_makespan`, `score`, `reason`.
  - Exit code 0 for valid and invalid submissions.
  - Exit code 2 with a "GRADER ERROR" reason only when the grader itself fails, e.g. `TXN_SPEC` is missing or the child interpreter cannot start.

## Isolation of untrusted code
- The parent's real stdout is duplicated privately and fd 1 is redirected to stderr, so only the final JSON line reaches stdout. The program's own output goes to the stderr log, indented with `    | `.
- The parent is non-dumpable (`PR_SET_DUMPABLE 0`): same-uid processes cannot ptrace it or open `/proc/<grader>/fd/*`.
- The parent is a child subreaper. After every run it SIGKILLs every descendant process, including double-forked or `setsid` daemons, so nothing keeps computing or survives into the next run.
- Landlock (when the kernel supports it): the program may read and execute anywhere, but write only to its run directory, `/dev/shm` and `/dev/null`/`zero`/`full`/`random`/`urandom`. The grader, the spec, `$HOME`, `/tmp` and every other location are protected. Processes outside the sandbox cannot be ptraced, and from Landlock ABI 6 they cannot be signalled either.
- When unprivileged user namespaces work (probed once per grading in a throw-away process):
  - the program runs in private user, mount, IPC and PID namespaces, as pid 2 under a tiny init;
  - it gets a fresh `/proc`, a private `/dev/shm` tmpfs and private SysV IPC/mqueues, and its capabilities are dropped;
  - it cannot see or signal any process outside, including the grader (`kill(-1)` included);
  - whatever it leaves behind dies with the namespace.
- Without private namespaces, the grader deletes SysV IPC objects, `/dev/shm` entries and `/dev/mqueue` entries that our uid created during the run, so nothing persists between runs.
- Every sandbox layer is best-effort. If Landlock or namespaces are unavailable, grading still proceeds and the results stay correct, because all answers are re-verified in the parent. However, file-system and signal isolation are then weaker: without a PID namespace the program could signal same-uid processes. For full protection, run the grader inside a per-submission container.

## Test-only knobs
- `TXN_GRADER_RUNS`, `TXN_GRADER_TIME_LIMIT`, `TXN_GRADER_MEM_LIMIT_MB`, `TXN_GRADER_DISK_LIMIT_MB` and `TXN_GRADER_NO_USERNS` exist only for `tests/run_tests.py`. They must not be set in production; the defaults are 3 runs, 600 s, 12 GiB, 2 GiB and namespaces on.
