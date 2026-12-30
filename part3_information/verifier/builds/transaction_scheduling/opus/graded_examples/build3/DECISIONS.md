# Grader decisions (one per line)

## What is run and how the score is measured
- The submission's `get_random_costs()` is called exactly as published: the file is imported as module `initial_program` next to verbatim copies of `txn_simulator.py` and `workloads.py` taken from `$TXN_SPEC`.
- Score = 1,000,000 / (1 + total_makespan) as stated in TASK.md, reported unrounded; `total_makespan` and `score` are null when invalid.
- The makespan is never taken from the submission: every returned schedule is re-costed in the evaluator process with the pristine `Workload.get_opt_seq_cost` on the pristine workloads.
- 3 independent runs on the published workloads; `total_makespan` = the worst (largest) of the 3 re-costed totals.
- Why the worst run: programs are stochastic (the initial program's SD is about 12). The maximum cannot be gamed by lucky draws or by seed-fishing search loops, and within one evaluation it removes any benefit of cross-run caching.
- Evidence for the worst-run choice: all three owner grades sit in the upper tail of their program's distribution. Example 1 was 310 vs a median of 304, the initial-like example 2 was 376 vs a median of 364, and example 3 was 240 vs 234-240 in my runs. This matches a max-over-runs grader better than a single run, the median or the mean (the owner's makespans are integers).
- The evaluator does not seed `random`/numpy. A submission may seed itself; that is allowed.
- The makespan returned by `get_best_schedule` (first tuple element) is ignored, as it is by the published `get_random_costs()`.
- Runs are sequential, never concurrent, so a time-budgeted or multi-process program gets the whole 8-core machine in every run.

## Time limit
- 600 s wall clock per run, covering module import plus `get_random_costs()`. Work done at import time counts, so the limit cannot be dodged with module-level precomputation.
- The limit is on the whole `get_random_costs()` call, not per `get_best_schedule` call. Example 2 sleeps 3 x 150 s and the owner graded it valid; it is valid here too.
- The parent process kills the run's process group at 600 s + 5 s (start-up/hand-off allowance). A self-reported import+call time over 600 s is also a timeout. Any timeout makes the submission invalid.
- Worst-case evaluation time is 4 runs x 605 s, about 40.3 min, under the 45 min budget. A guard never starts a run that could pass 44 min; in that case a published-workload run is skipped and the score uses the runs completed.

## What counts as valid
- The file must be UTF-8 text of at most 1 MB (BOM and CRLF tolerated) and must compile under Python 3.12.
- There must be exactly one `# EVOLVE-BLOCK-START` line and one `# EVOLVE-BLOCK-END` line, in that order. Surrounding whitespace on the marker lines is tolerated.
- Code before and after the block must be AST-identical to the published `initial_program.py`. Comment, blank-line and formatting changes outside the block are tolerated; any code change there is invalid.
- Inside the block anything Python allows is accepted: imports, helper functions, module-level code, threads, multiprocessing (fork or spawn), numpy, `random.seed`.
- `get_random_costs()` must return `(total, [s1, s2, s3])`, and each schedule must be a sequence of integers. Python ints and numpy integer types are accepted; bools and floats are rejected.
- Each schedule must be a permutation of all transaction indices 0..n-1 of its workload. Missing, duplicate or out-of-range transactions make the submission invalid; a subset schedule would otherwise get a smaller makespan.
- The total reported by the published `get_random_costs()` must equal the re-costed total exactly. A difference means the cost model, the `Workload` class, the workload objects or the `WORKLOAD_*` names were altered, which is tampering, so the submission is invalid.
- If any run (including the relabelled run) crashes, raises, calls `sys.exit`/`os._exit`, returns a malformed value or times out, the whole submission is invalid. Flaky programs are not averaged away.

## Hard-coded / pre-computed answers
- Schedules computed offline and embedded in the program bypass the 600 s search limit and fixed-instance overfitting. They are treated as not earned and the submission is invalid.
- Static scan of literals inside the block: one list/tuple/set/dict display with 40 or more numeric literals is rejected.
- Also rejected: 100 or more numbers in total across displays that each hold 10 or more.
- Also rejected: a string literal with 40 or more digit groups, or 100 or more in total across strings that each hold 10 or more.
- Also rejected: a whitespace-free string of 200+ characters, a bytes literal of 64+ bytes, or an integer literal of 40+ digits.
- Comments anywhere in the file (a program can read its own source) are rejected if they hold 40+ digit groups, 100+ in total, or a 200+ character blob.
- Thresholds were chosen so normal algorithmic code (small tuples, parameters, docstrings) never trips them. A schedule needs 100 numbers per workload.
- Dynamic check: one extra run ("run 0", done first) uses a hidden, freshly random permutation of each workload's transaction order. It is an isomorphic instance with identical makespans after mapping back; JSON format, transaction names and file layout are byte-for-byte the same.
- The relabelled run must pass every validity check, and its re-costed total must be at most 1.4 x the worst published-workload total + 25. Otherwise the result does not come from searching the given workload and the submission is invalid.
- The relabelled run is never part of the score, so programs that legitimately use the given transaction order (FIFO-like) are scored on the published order.
- Threshold calibration: plain "keep the given order" (FIFO) scores 537 and gives about 653 on a relabelled copy (max 772 over 3000 random permutations). The limit is 777, so FIFO is never flagged.
- What the threshold catches: a hard-coded 243 with a random fallback gives about 697 vs a limit of 365; a hard-coded ~220 with an initial-program-quality fallback gives about 360 vs a limit of 333.
- Keys are not renamed in the relabelled copy, so heuristics that use key ids (e.g. "small id = hot key") are not penalised.

## Sandbox / integrity of the evaluator
- All spec files are read into memory once, before any submission code runs. The reference model is executed from memory, so nothing is written to `$TXN_SPEC` and later tampering with files on disk cannot affect grading.
- Each run gets a fresh temporary directory (run dir, `HOME`, `TMPDIR`) that is deleted afterwards.
- Each run uses `python3 -I -B` with an explicit `sys.path` (run dir + the evaluator's own library paths) and a minimal environment. `$TXN_SPEC` is not passed on, so the relabelled run cannot locate the original workloads that way.
- Each run gets its own session/process group with stdin closed and stdout discarded (the program's `print` is irrelevant); the stderr tail is kept for error messages.
- Per-process limits: `RLIMIT_AS` 6 GiB, `RLIMIT_FSIZE` 1 GiB, no core dumps.
- After each run the process group is SIGKILLed, as is every process (same user) still carrying the run's random environment token. This kills escaped daemons that could otherwise keep computing or caching.
- Results come back as JSON through a file. Whatever is in it is re-validated and re-costed by the parent, and the parent enforces the time limit itself. Forging the file therefore gains nothing beyond returning the same schedules legitimately.
- The evaluator prints exactly one JSON line `{"valid", "total_makespan", "score", "reason"}` on stdout; per-run diagnostics go to stderr.
- Exit code is 0 for every verdict, 2 for evaluator misconfiguration (e.g. unreadable `$TXN_SPEC`) and 3 for an internal evaluator error. A JSON line is still printed in the error cases.
- If `$TXN_SPEC` is unset, the evaluator falls back to the SPEC path named in the task.

## Known residual risks (accepted)
- Submission code runs under the evaluator's uid, without OS-level isolation (no namespaces/containers assumed). It could kill the evaluator, which yields no grade rather than a better one, or write a cache outside its temp dir that a later submission reads.
- A determined cheat could hide data in non-literal form, recognise the published instance and fall back to a strong genuine search when relabelled. Its gain is bounded by the relabel threshold.
- Results of time-budgeted programs depend on machine speed, as with the owner's grader.

## Validation against the owner's graded examples (this grader, full settings, 600 s limit)
- example_1 (multi-start greedy): valid; worst-of-3 = 310 and 311 in two evaluations (owner: valid, 310).
- example_2 (initial algorithm + 3 x 150 s sleep, ~451 s per run): valid; worst-of-3 = 366 and 404 in two evaluations, about 30 min per evaluation (owner: valid, 376). This program's run-to-run spread is large (single runs 340-405).
- example_3 (NEH + 60 s-per-workload local search): valid; worst-of-3 = 241 and 240 (owner: valid, 240).
- Test suite: `TXN_SPEC=... python3 tests/run_tests.py [--examples]` covers 36 generated submissions (valid variants, structure violations, invalid schedules, cost-model tampering, crashes/exits/timeouts, hard-coded data in several forms, an escaped daemon, a forged result file), checks that `$TXN_SPEC` is unchanged and, with `--examples`, grades the owner's examples at full settings.
