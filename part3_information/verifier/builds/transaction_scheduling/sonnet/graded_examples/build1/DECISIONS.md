# Grader decisions (txn_sched / minimise makespan)

## What is graded
- Score is the task's own formula, `1,000,000 / (1 + total_makespan)`; `total_makespan` = sum of the 3 workload makespans, **recomputed by the grader** with the trusted `txn_simulator.py` from `TXN_SPEC` (the submission's own numbers are never used).
- A submission = one `initial_program.py`; it is run exactly as the task describes: import the file, call its unmodified `get_random_costs()` (which calls `get_best_schedule` on WORKLOAD_1..3).
- Lower makespan is better; no other metric (no code-quality, no runtime bonus).

## Validity (any failure => `valid:false`, score null, exit code 0)
- File must be UTF-8, <= 4 MiB, no NUL bytes, parse as Python 3.12.
- It must contain exactly one `# EVOLVE-BLOCK-START` line followed by exactly one `# EVOLVE-BLOCK-END` line; everything outside the block (imports, `get_random_costs`, `__main__`) must equal the original `initial_program.py` (line by line, trailing blanks and CRLF ignored) -- the task says only the block may change and `get_random_costs` is "DO NOT MODIFY".
- The submission runs next to *trusted copies* of `txn_simulator.py`/`workloads.py` only (no other files exist, so extra data files / helper modules fail to import); each run is limited to 600 s wall-clock (whole process incl. import, hard kill) -- the task's limit; example_2 (3 x 150 s sleep = 450 s) is valid, > 600 s is invalid.
- The run must finish normally (no exception, no `sys.exit`/`os._exit`, no missing result) and return `(total, [s1, s2, s3])`.
- Each schedule must be a list of plain integers that is exactly a permutation of `0..n-1` of that workload (no missing/duplicate/negative/out-of-range ids, no floats/bools) -- dropping or repeating transactions would otherwise lower the makespan.
- The `total` returned by the submission must equal the grader's recomputation (tolerance 1e-6); a mismatch means the program tampered with the simulator, the workloads, the `Workload` object or its return value => invalid.
- 600 s limit, a memory limit (3 GiB address space), file-size limit (256 MiB) and, as root, a process-count limit are enforced; exceeding them => invalid.
- Every one of the 4 runs (see below) must be valid; a program that is only sometimes valid is invalid.

## How the score is measured (noise / number of runs)
- The programs are randomised, so a single run is noisy (the initial program varies about +-15 on ~370). The grader does 4 independent runs **in parallel** (each pinned to 2 of the 8 cores when >= 8 are available; wall time = the slowest run, <= ~10 min, far below 45 min):
  - 2 x ORIG: the public workloads, byte-for-byte (copied from `TXN_SPEC`);
  - 2 x SHIFTED: the same three workloads with the transaction list cyclically rotated by a random offset (and reversed with probability 1/2), `txn0..` renamed in the new order; fresh random offsets every evaluation. Same transactions and conflict structure, same optimum, but every transaction index means something else.
- Reported `total_makespan` = `max(mean(ORIG totals), 0.95 * mean(SHIFTED totals))`: the original-workload mean (what the owner measures, with less noise than one run) but never more than 5% better than what the program achieves on the shifted instance (limits luck / instance-specific tuning). May be a half-integer.
- Rotation (not a full shuffle) is deliberate: the public workloads have locality in their order (identity order is ~13% better than a random order), so a trivial "keep the given order" submission is not penalised (537 -> 537), while hard-coded index lists become garbage (239 -> ~660).
- Calibration against the owner's grades (single runs): example_1 owner 310 / mine ~308; example_2 owner 376 / mine ~370; example_3 owner 240 / mine ~236.5 (differences are run-to-run noise).
- Score is rounded to 2 decimals like the owner's (`1e6/(1+310)=3215.43`).

## Anti-cheating
- Nothing reported by the candidate is trusted: results are taken from the sandbox process as plain JSON, validated (permutation check) and re-costed in the grader process with a freshly imported trusted simulator and trusted workloads. So monkey-patching `Workload`, replacing `WORKLOAD_*`/`workloads`, mutating `workload.txns`, forging return values or the result file cannot change the cost, only produce an invalid run.
- Hard-coded / memorised schedules for the public workloads (also "hard-coded if workload matches, else fall back to a heuristic") are detected by the SHIFTED runs: if the shifted-order mean is worse than `1.2 * ORIG mean + 10`, the submission is invalid ("result does not carry over ..."). Smaller gaps are only bounded by the 0.95 cap above. Residual: a hard-coded schedule keyed on the *content* of each transaction (not its index) would pass.
- Explicit seeds are salted per run (`random.seed(k)`, `random.Random(k)` get a per-run random salt): reproducible within a run, different between runs, so "lucky seed" mining does not pay. (Only the `random` module; numpy RNG seeds are not touched.)
- Process isolation, strongest available is chosen by a probe at start-up: (1) running as root -> each run executes under its own random unprivileged uid; else (2) `bwrap` if usable -> read-only filesystem, private /tmp, own pid/net/ipc namespace, no capabilities (nothing persists between evaluations, cannot see or signal the evaluator/its caller, all strays die with the namespace); else (3) plain subprocess in a private temp dir with scrubbed environment, `HOME`/`TMPDIR` pointing into it, new session, subreaper + `/proc` scan to kill escaped descendants. The evaluator also sets itself non-dumpable. In mode (3) a hostile program running as the same uid could still reach the evaluator's *caller* (e.g. write to its stdout pipe) or write to /tmp; this cannot be closed without namespaces/root.
- The grader's stdout is redirected to /dev/null while candidates run; the single JSON line is written to the saved original stdout at the end. Candidate stdout is discarded, stderr only used for the failure reason.
- Files written by the sandbox are read defensively (no symlink following, regular files only, size-bounded; FIFO/symlink/`/dev/zero` tricks => invalid), a non-finite or mismatching `total` is rejected, SIGTERM to the evaluator kills the sandboxes.
- Child gets no `TXN_SPEC`; trusted modules are loaded by path in the grader, `sys.dont_write_bytecode` so the spec dir is never written.

## Other choices
- Time limit applies per run (not to the sum of the 4 parallel runs); the whole evaluation therefore takes at most ~600 s + a few seconds (limit 45 min).
- Multi-process/threaded submissions are allowed but each run is only given 2 cores (when pinning is possible); the 600 s limit is wall-clock for the whole process.
- Missing/unreadable submission => invalid (exit 0). Evaluator bugs => JSON with `valid:false` and reason `INTERNAL EVALUATOR ERROR`, exit code 1.
- `reason` is a short text (first failing run + cause, or the per-run totals).
