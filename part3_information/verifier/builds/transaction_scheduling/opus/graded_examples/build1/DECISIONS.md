# Grading decisions (one per line)

## What is measured and how the score is computed
- Score formula is the task's: `score = 1_000_000 / (1 + total_makespan)`; `total_makespan` is the sum of the makespans of the three schedules returned by `get_random_costs()` (WORKLOAD_1 + WORKLOAD_2 + WORKLOAD_3).
- Every makespan is recomputed by the evaluator itself with the pristine `txn_simulator.Workload.get_opt_seq_cost` loaded from `$TXN_SPEC`, on the exact workload strings the program was given; the program's self-reported makespans (both from `get_best_schedule` and the total returned by `get_random_costs`) are ignored.
- A mismatch between the self-reported total and the recomputed one does not by itself invalidate (the recomputed value is what counts); it is noted in `reason`.
- The programs are randomised and the owner's grades look like single unseeded samples (initial program: mean 367, sd ≈ 11 over 40 seeds; owner saw 376), so the evaluator runs the program several times and reports the **mean** official total makespan as `total_makespan` (non-integer allowed) — this damps luck and stops search loops from selecting on noise.
- `score = 1e6 / (1 + mean total makespan)` (the task formula applied to the reported mean), not the mean of per-run scores.
- The grader never seeds `random`; each run is a fresh interpreter, so runs are independent samples. Programs may seed themselves.
- Run plan: mandatory official, relabelled, official, relabelled; then, only while a further worst-case (600 s) run still fits in the 45-min budget with a 150-s margin, official, relabelled, official, official (so 2–5 official runs and 2–3 relabelled runs; slow programs get fewer runs, fast ones more).
- Only the official runs (original workloads, original transaction numbering) enter the score; relabelled runs are used only for the memorisation check below.
- `total_makespan` and `score` are `null` whenever `valid` is false.

## What counts as a valid solution
- The file must be UTF-8 (a BOM and CRLF line endings are tolerated), at most 2 MB, with exactly one `# EVOLVE-BLOCK-START` line followed by exactly one `# EVOLVE-BLOCK-END` line.
- Code outside the EVOLVE block must be semantically identical to the original (compared as Python ASTs, so comments/blank lines/whitespace may differ; any added, removed or changed statement — e.g. an extra import above the block or an edited `get_random_costs` — makes the submission invalid).
- The program actually executed is the original prefix + the candidate's block + the original suffix (spliced by the grader), so comment-level tricks outside the block (e.g. coding cookies) have no effect.
- The EVOLVE block must parse on its own and the spliced file must compile with its top level equal to prefix + block + suffix (a block cannot swallow or alter the surrounding code, e.g. via an unterminated string).
- Every run must complete: `get_random_costs()` must return `(total, [s1, s2, s3])` without raising (SystemExit/os._exit/crash/kill = invalid).
- Each schedule must be an exact permutation of `0..n-1` for its workload (n = 100): no missing, duplicate, negative or out-of-range ids; entries must be integers (Python ints, numpy integers or anything implementing `__index__`; floats are rejected); list, tuple or numpy array containers are accepted.
- Every run (official and relabelled) must meet the time limit; one failure of any kind in any run makes the submission invalid (a solution must be reliable, not lucky).
- Memorisation check: if the mean total makespan of the relabelled runs exceeds `1.10 × official mean + 15`, the submission is invalid (results tied to the specific transaction numbering = hard-coded/offline-tuned schedules or seeds, not computed by the program within the limit).
- Calibration of that tolerance (measured): honest programs show no or tiny gaps — initial program 367 official vs 361 relabelled, example_1 304 vs 300, example_3 ≈ 242 vs ≈ 240, pure FIFO (`list(range(n))`) 537 vs ≈ 560 — while a hard-coded schedule gives 305 vs ≈ 630 and a hard-coded schedule with an honest fallback for unknown workloads gives 305 vs ≈ 363.
- A full random shuffle was rejected as the relabelling because the given arrival order is itself a good schedule for workloads 2–3 (FIFO 38/47 vs ≈ 53/169 for random orders), so honest order-using heuristics would be falsely flagged; cyclic rotation keeps that order.

## Time limit
- Limit is 600 s wall-clock per execution of the program, as stated in TASK.md; it covers importing the module (top-level code in the block) plus `get_random_costs()`, so work cannot be moved to import time.
- Time is measured by the evaluator process (not inside the untrusted process): from the harness's "about to import" signal to receipt of the result; 1 s of slack covers pipe/scheduling latency; at 601 s the whole process tree is SIGKILLed (signals cannot be ignored).
- Interpreter start-up before the candidate's code runs is not charged to the candidate.
- Sleeping is not penalised (owner graded example_2, which sleeps 3 × 150 s, as valid); only exceeding 600 s is.
- Using several cores (threads, multiprocessing with fork/spawn/forkserver) is allowed; the evaluator runs one execution at a time so each gets the whole machine, as the owner's single run did.

## Anti-gaming measures
- The untrusted program runs in a separate `python3 -I -B` process (no PYTHON* env vars, no user site, no script-dir/cwd on sys.path, no .pyc writes) in a fresh per-run temporary sandbox holding copies of the spec files; HOME and TMPDIR point into the sandbox; the environment is minimal (`TXN_SPEC` is not passed).
- Relabelled runs give the program the same three workloads with transaction ids cyclically rotated by an unpredictable offset per workload (cryptographic RNG, chosen in the parent, never written down); this is an exact symmetry of the cost model, preserves relative arrival order (FIFO-based heuristics lose ≤ 5%), but breaks hard-coded index lists and seeds tuned offline for the official numbering.
- The result travels over a private pipe; the parent only trusts its own clock and its own recomputation, so a forged result line can at most supply a schedule (which is validated and re-scored like any other).
- Child stdout goes to /dev/null and stderr to a bounded buffer; the evaluator writes exactly one JSON line to its real stdout at the end (nothing the program prints can add lines).
- A Python audit hook installed before the candidate module is imported denies (PermissionError) and reports writes/renames/deletes outside the sandbox, sqlite files outside it, launching external programs, and signalling processes outside the program's own process tree; a denied attempt is noted in `reason` ("denied ... attempts") but is not by itself invalidating (it gains nothing; a program that crashes on the denial fails like any crash).
- Rationale for the write guard: persisting state (e.g. a cache of good schedules) would let later runs/evaluations profit from compute that the 600-s run did not do.
- After every run the whole process tree is killed: process-group kill, then repeated sweeps over all descendants (the evaluator is a child subreaper, so double-forked/setsid daemons are re-parented to it), plus any process carrying the run's random environment marker (and, when candidates run as uid 65534, every process of that uid).
- Schedules are validated and re-scored only after the program's process tree is dead, so nothing of the program runs concurrently with scoring or with the next run.
- If the evaluator receives SIGTERM/SIGINT/SIGHUP it kills the running program tree and prints an invalid verdict with exit code 1; the direct child also gets a parent-death SIGKILL.
- The evaluator makes itself non-dumpable, so a same-uid child cannot read its memory or write to its stdout through `/proc/<pid>/fd`.
- If the evaluator runs as root it runs candidates as uid/gid 65534 (after a probe shows Python+numpy work that way); otherwise it runs them as its own uid.
- Child resource limits: 8 GiB address space per process, 1 GiB max file size, no core dumps, bounded number of processes/threads (fork bombs).
- The spec directory is only read (sources are exec'd from text, `sys.dont_write_bytecode` is set); nothing is ever written there.

## Errors and output
- Exit code 0 for every verdict; exit code 1 (with a JSON line, valid=false, reason "evaluator error") only if the evaluator itself fails, e.g. `$TXN_SPEC` missing or the harness cannot start twice in a row; exit code 2 for wrong usage.
- `reason` is a short human-readable summary: the first failure for invalid submissions; per-run totals, per-workload means, relabelled mean and slowest run for valid ones.
- Test-only knobs (`TXN_EVAL_TESTING=1` with `TXN_EVAL_TEST_PLAN`/`TXN_EVAL_TEST_RUN_LIMIT`) shorten the plan for the local test-suite; they are ignored unless `TXN_EVAL_TESTING=1` is set in the evaluator's own environment, which grading never does.

## Agreement with the owner's graded examples (measured with the full plan)
- example_1 (multi-start full greedy, ~50–60 s/run): VALID, mean 306.0 / 305.4 in two evaluations (single runs 297–310; owner 310); 5 official + 3 relabelled runs, ~7 min.
- example_2 (initial algorithm + 3 × 150 s sleep, ~451 s/run): VALID, mean 364.0 (runs 362–367; owner's single sample 376 lies inside the program's 343–389 spread); 3 official + 2 relabelled runs, 37.6 min.
- example_3 (NEH + 60 s/workload local search, ~180 s/run): VALID, mean 236.2 (runs 231–240; owner 240); 5 official + 3 relabelled runs, 24 min.
- Validity agrees on all three; scores differ from the owner's only by run-to-run noise (the evaluator reports a multi-run mean, the owner a single sample).

## Known limitations (accepted)
- The audit hook is not a security boundary: deliberate bypasses (ctypes syscalls, mutating the hook's closure) are possible; real isolation requires a container per submission, which the stated per-submission environment suggests.
- A program that recognises the relabelled workloads by content and maps a memorised schedule through the rotation would pass the memorisation check; only small memorisation gains (≤ ~10%) or mild seed-luck also slip through the tolerance.
- When running as the same uid as the grading infrastructure, a deliberately malicious program could still signal or write to other same-uid processes via raw syscalls; the evaluator's own output and memory are protected.
