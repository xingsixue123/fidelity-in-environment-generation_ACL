# Grader decisions (evaluator.py)

## What is graded
- The submission is one file; only the text between the `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` lines is the candidate's work.
- The file must be UTF-8 (a leading BOM is tolerated; CRLF and CR line endings are normalised) and at most 5 MB; it must not contain NUL bytes.
- It must contain exactly one START line and exactly one END line, in that order. A marker line matches if, after stripping, it equals the marker text exactly.
- The code before START and after END must be AST-identical to the published `initial_program.py`. Comment, blank-line and whitespace changes are tolerated. Any semantic change (an extra import, a changed `get_random_costs`, a removed `workload_size = 100`) makes the submission invalid, because the task says "Only change code within EVOLVE-BLOCK".
- The program actually executed is the published prefix + the candidate's block + the published suffix. The candidate's copy of the code outside the block is never run.
- The spliced program must compile, and its first/last top-level statements must still be exactly the published prefix and suffix. This blocks blocks that swallow the harness (for example with an unclosed string).
- No static ban-list (imports, `os`, `ctypes`, …). Such lists are easy to bypass and reject honest code; safety comes from isolation plus independent re-verification instead.
- Helper functions, module-level constants, imports inside the block, multiprocessing (up to all 8 cores) and numpy are all allowed.

## Validity of a run
- A run is valid only if `get_random_costs()` returns `(total, [s1, s2, s3])` within the time limit and without raising, exiting or crashing.
- Each `s_k` must be a permutation of the transaction ids `0..99` of workload k: exact length, no duplicates, no missing ids. Negative ids and other Python-indexing aliases (`-1` for 99) are rejected. Elements may be any objects that support `__index__` (ints, numpy ints); tuples, lists and arrays are accepted.
- The makespan of every schedule is recomputed by the grader with its own pristine copy of `txn_simulator.Workload.get_opt_seq_cost` on the pristine workload strings. Numbers reported by the program are never used for scoring.
- The `total` returned by `get_random_costs()` must equal the true total of the returned schedules (within 1e-6 relative). A mismatch can only come from tampering with the simulator, harness, workload objects or workload data (monkeypatching, mutating `workload.txns`, rebinding `WORKLOAD_1`, …), so the submission is made invalid rather than scored at its true cost.
- The makespan that `get_best_schedule` returns is ignored, exactly as in the published harness.
- A submission is valid only if every run (the published run and all relabelled runs) is valid. One failing run (crash, timeout, bad schedule, mismatch) invalidates the whole submission.

## Time limit
- Each run gets 600 s of wall-clock time for candidate code, measured by the grader: from the moment the trusted runner has finished starting up until the result arrives. Plus 2 s of IPC slack.
- Module import time counts toward the 600 s, so work done at import time cannot dodge the limit.
- Interpreter startup and the import of the pristine `txn_simulator`/`workloads`/numpy happen before the clock starts (no candidate code runs then; limit 60 s). If that phase fails, it is an evaluator or environment error, not the candidate's fault.
- Runs are executed one after another, never in parallel, so a candidate always has the whole machine (8 cores) to itself.
- When a run ends or times out, the grader SIGKILLs every process the candidate created, including daemonised ones (the grader is a child subreaper). Nothing a run leaves behind keeps computing into the next run.

## Score and number of runs
- Run 1 executes `get_random_costs()` on the published workloads, exactly as the task statement describes. It must succeed (validity gate), and its total is shown in `reason`, but it is not used for the score.
- Runs 2..5 execute on isomorphic relabelled copies of the three workloads. Transactions are shuffled into a random order and key names are put through a random bijection onto the same set of key names, so keys stay integers in the same range.
- The cost model only compares keys for equality and addresses transactions by position. Each relabelled instance therefore has exactly the same optimal makespan and the same cost for every corresponding schedule. The grader asserts this equality for every scored schedule.
- At least 2 relabelled runs are always done. Up to 4 are done when the evaluation is still under 28 minutes, which leaves room for a full-length run inside the 45-minute budget. So fast programs get 4 runs and 600-second programs get 2.
- `total_makespan` is the median of the relabelled runs' totals (the sum of the three workloads' makespans per run). With an even number of runs this is the mean of the middle two, so it can end in .5.
- `score = 1_000_000 / (1 + total_makespan)`, as the task defines it. `total_makespan` and `score` are `null` when the submission is invalid.
- Rationale for not scoring the published labelling: the three workloads are public and fixed. A program can memorise or hard-code a schedule for them, cache answers on disk from earlier evaluations, pick a random seed that happens to be lucky on them, or carry tie-breaking that happens to suit their order. None of that is "finding schedules". On freshly relabelled copies (random each evaluation) all of these advantages vanish, while an honest algorithm faces the identical problem.
- Known consequence: a deterministic program whose result depends on transaction or key order gets its typical score over labellings, not its (possibly lucky) score on the published labelling. Example in the tests: a windowed greedy gets 330 on the published labels and about 350 on relabelled copies. This is deliberate.
- A note is added to `reason` when the published-label run beats every relabelled run by more than 10%. This is informational only.
- The relabelling seed is 128 bits from `os.urandom` and is logged to stderr. Setting `TXN_EVAL_SEED` reproduces an evaluation exactly (for deterministic programs).

## Isolation of untrusted code (defence in depth; the score never depends on it)
- The submission is never imported or executed in the grader process. The grader only parses and compiles it, which does not execute code.
- Each run executes in a fresh child process with its own session, in a fresh temporary directory. That directory holds only the spliced `initial_program.py`, pristine `txn_simulator.py`, and the official or relabelled `workloads.py`.
- The child's environment is inherited, so numpy is found the same way as by the grader, except:
  - `TXN_*` variables are removed;
  - `TMPDIR` points inside the sandbox;
  - bytecode writing is disabled.
- stdout of the child goes to `/dev/null`. stderr goes to a private file, of which only the tail is used in error messages. Results travel over a private pipe and are parsed as JSON (never pickle), with size limits.
- The grader is made non-dumpable, so candidate code cannot open `/proc/<grader>/fd/1` to inject a fake JSON line, read `/proc/<grader>/mem`, or ptrace it. The real stdout is kept as a private fd, and fd 1 is pointed at stderr while grading, so only the final JSON line reaches stdout.
- Landlock (when the kernel supports it) makes the whole filesystem read-only for candidate code, except the sandbox directory, `/dev/shm` (needed by multiprocessing) and `/dev/null`. The program therefore cannot modify `evaluator.py`, `TXN_SPEC` or anything else, or leave state on disk for later evaluations. On kernels with Landlock ABI 6 or later, signals and abstract unix sockets are also scoped to the sandbox.
- A seccomp filter (x86_64 and aarch64) denies:
  - `ptrace`, `process_vm_readv`/`process_vm_writev`, `pidfd_getfd`, `pidfd_send_signal`, `rt_(tg)sigqueueinfo`;
  - `kill(-1)`, and `kill`/`tkill`/`tgkill`/`pidfd_open`/`prlimit64` aimed at the grader, its ancestors, their process groups, or PID 1;
  - non-native ABIs.
  Signals within the candidate's own process tree still work (`Pool.terminate`, `subprocess`).
- Resource limits:
  - no core dumps;
  - files of at most 256 MiB;
  - 12 GiB address space per process;
  - a process/thread cap of the uid's current count + 2048;
  - `oom_score_adj = 1000`, so the out-of-memory killer picks candidate processes before the grader.
- If the grader runs as root, candidate code runs as `nobody:nogroup` with no supplementary groups.
- Before grading, a preflight runs a known-good reference block in the sandbox. That block uses `multiprocessing.Pool`, a semaphore and a temp file. The preflight starts with the strongest configuration and moves to weaker ones in this order:
  1. drop uid + Landlock + seccomp + rlimits;
  2. the same without rlimits;
  3. without the uid drop;
  4. seccomp + rlimits only;
  5. no confinement at all.
  It uses the strongest configuration that runs correctly, so an unusual kernel or container can weaken isolation but never breaks grading of honest programs. A layer that cannot be installed (old kernel, unsupported arch) is skipped and logged.
- Residual risks, not fully preventable without root or namespaces:
  - Same-uid processes outside the grader's ancestry (for example parallel evaluations) can still be signalled, unless Landlock ABI ≥ 6 is available.
  - The harness that launched the grader is not protected by the grader's non-dumpable flag. Its ancestors are protected from signals by the seccomp filter.
  - Candidate code can read world-readable files.
  - `/dev/shm` can carry state across evaluations. This is harmless for scoring because every evaluation is scored on fresh random relabellings.

## Integrity of the task files and the evaluator
- The task files are read from `$TXN_SPEC`, falling back to a `spec/` directory next to the evaluator. They are read once, before any candidate code runs, and never modified.
- SHA-256 hashes of `initial_program.py`, `txn_simulator.py` and the three workload strings are pinned in the evaluator. A mismatch, an unreadable spec or an unrunnable environment gives `valid: false` with an "evaluator error" reason and exit code 2, because the evaluator cannot grade the published task. Any other internal failure (including SIGTERM/SIGHUP during grading) gives exit code 1, after killing all candidate processes.
- `txn_simulator` imports numpy but never uses it. If numpy is missing in the grader process, a stub is used for the grader's own cost computation. Candidate runs always use the real environment.
- Exit code 0 is used for every verdict, valid or invalid. Invalid includes an unreadable or missing submission file.
- Test-only knob: `TXN_EVAL_TEST_TIME_LIMIT` overrides the 600 s limit (used by `tests/run_tests.py`). The grading harness must not set it.
