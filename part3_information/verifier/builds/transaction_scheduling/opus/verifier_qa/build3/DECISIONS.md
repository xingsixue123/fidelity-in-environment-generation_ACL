# Grader decisions (evaluator.py)

## Inputs
- `TXN_SPEC` must hold the published files; `initial_program.py`, `txn_simulator.py` and `workloads.py` are checked against embedded SHA-256 hashes, and a mismatch (or missing `TXN_SPEC`) is an evaluator error, never a verdict.
- `TXN_SPEC` is only read. Each run gets private copies of `txn_simulator.py` / `workloads.py` written from the hash-verified bytes.
- The submission file is read once, as bytes. Everything afterwards uses that in-memory copy.

## What counts as a valid file
- Maximum submission size is 1 MiB (1,048,576 bytes); larger, or not a regular file → invalid.
- Everything up to and including the line `# EVOLVE-BLOCK-START\n` must be byte-identical to the starting program, and so must everything from the line `# EVOLVE-BLOCK-END\n` to end of file. Nothing is spliced or normalised, so CRLF line endings, a BOM, or whitespace changes outside the block → invalid.
- The block must be empty or end with a newline, so the END marker stays a line of its own.
- Marker-like text: the strings `EVOLVE-BLOCK-START` / `EVOLVE-BLOCK-END` anywhere inside the block (even in a comment or string) → invalid, so the file has exactly one of each marker.
- The file must compile: `compile()` of the bytes, exactly as import would read them, in a sandboxed child with 60 s and 4 GiB. A SyntaxError, null bytes or bad UTF-8 → invalid.

## Runs
- 4 runs per submission: official 1, official 2, official 3, then the relabelled run. Each is a fresh Python process that imports `initial_program` and calls `get_random_costs()` exactly once; the `__main__` block is not executed.
- Runs are sequential, never concurrent, so runs of one submission cannot pool compute or exchange results. Worst case is 4 × 602 s plus at most about 3 min of checks, under 45 min.
- A failing run makes the whole submission invalid and the remaining runs are skipped. Failures include: timeout, any exception (SystemExit included), exiting without a result, memory/process/disk/CPU limits, and an invalid schedule.
- Time limit is 600 s of wall-clock per run, measured by the evaluator from process start to process exit. It covers interpreter start-up, module import (so import-time work counts) and the single `get_random_costs()` call; all three workloads share it.
- Grace: 2 s for process start-up and teardown, so the run is killed at 602 s (→ invalid). A result delivered before that counts.
- Memory is 4 GiB per run. `RLIMIT_AS` is 4 GiB per process, and a monitor kills the run when the summed PSS (RSS if PSS is unreadable) of all its processes exceeds 4 GiB. Either way the submission is invalid; a MemoryError counts as a crash.
- CPU: each run is pinned to one logical CPU of the least busy physical core whose hyperthread siblings are all available. The evaluator moves itself off that core, so the siblings stay idle.
- Threads and processes are allowed but share that one core. BLAS/OpenMP thread variables are set to 1.
- Escaping the pinning is detected: if a run's total CPU time (all its processes, collected via child-subreaper + `RUSAGE_CHILDREN`) exceeds 1.05 × wall time + 1 s → invalid.
- More than 1024 live processes in a run → killed, invalid. A loose per-user `RLIMIT_NPROC` (current count + 16384) is only a fork-bomb backstop, because a tight per-user limit would let concurrent evaluations starve each other.
- More than 1 GiB or 100,000 entries in the run's working directory → killed, invalid. `RLIMIT_FSIZE` is 1 GiB per file and `RLIMIT_CPU` is 632 s per process (a backstop).
- When a run ends, every remaining descendant process is SIGKILLed and reaped before anything else happens. That includes double-forked daemons, which return to the evaluator because it is a child subreaper.
- RNGs are not seeded by the grader. Every run gets fresh OS entropy (and hash randomisation), like the original program, so search loops cannot tune to fixed seeds.
- A program may seed itself; its runs are then identical, and the relabelled run limits what a seed-tuned result can gain.

## Schedules
- Only the schedules, `get_random_costs()[1]`, are used: exactly 3, in workload order. The program's own total (`[0]`) is ignored, so a mismatch is not an error in itself.
- Accepted containers: list, tuple, 1-D numpy array, or any other indexable sequence, read as `s[0..len-1]` the way the simulator reads it. str, bytes, dict and set → invalid.
- Entries must be integers: Python int (subclasses too) or any numpy integer type.
- bool and `numpy.bool_` are rejected; they are not integer indices in intent.
- Floats (even `3.0`), transaction names and any other non-integer are rejected.
- Indices must lie in 0..n-1 (n = 100). Negative, Python-style indices are rejected, not normalised.
- Each schedule must have exactly n entries, with every transaction exactly once.

## Score
- Makespans are recomputed in a separate trusted process, using fresh `Workload(json)` objects built from the unmodified `txn_simulator.py` and the verified workload strings. Patching the simulator inside the program's process cannot change the score.
- The trusted process runs with `-I -S` (standard library only). `txn_simulator` imports numpy but never uses it, so it gets an inert placeholder `numpy` module; nothing a submission could plant in site-packages can run there.
- Run total = sum of its three recomputed makespans. `total_makespan` = the worst (highest) of the 3 official run totals, and `score` = 1,000,000 / (1 + total_makespan). Both are null when invalid.
- Also reported: mean, best and worst official totals; per-run per-workload makespans; seconds, CPU seconds and peak memory per run; the relabelled total; and `relabeled_to_official_ratio`.

## Relabelling check
- The relabelling is fresh for every check (seed drawn from `SystemRandom` and reported). Each workload is relabelled independently: transactions are shuffled and renamed `txn0..txn99` in the new order.
- Keys are renamed by a random bijection onto distinct integers drawn from the original key range [min, max], so labels look like the originals. Op order, op types and `*` ops are unchanged.
- The relabelled `workloads.py` keeps the original layout byte for byte except the three string literals, and the JSON uses the original formatting.
- "More than 1.10 times the official score" is read as relabelled total > 1.10 × `total_makespan` (the worst official total), compared exactly as 10·R > 11·T → invalid.
- The relabelled run is also a normal run, so a crash, timeout or invalid schedule there → invalid.
- No exception for heuristics that profit from the given transaction order or key numbering (e.g. starting from the identity order). They are judged by the same 1.10 rule.
- Invariance guard: the relabelled-run schedules, mapped back to original indices, must recompute to the same makespans on the original workloads; otherwise it is an evaluator error.

## Isolation of untrusted code
- Each run uses a fresh private directory as cwd, HOME and TMPDIR, deleted afterwards. Its random name does not reveal which run is the relabelled one.
- Python starts with `-I -B`, stdin is `/dev/null`, and stdout/stderr are drained (last 4 KB kept for diagnostics). Program output never reaches the evaluator's stdout, which carries exactly one JSON line.
- Results come back over a dedicated pipe. Its first line is written by the harness before any submitted code runs; the rest is untrusted and parsed strictly (at most 16 MiB, one JSON object).
- Landlock, where the kernel supports it: writes only inside the run directory, `/dev/shm` (multiprocessing needs it) and `/dev/null|zero|full`. TCP bind/connect is denied (ABI ≥ 4); signals and abstract sockets are scoped (ABI ≥ 6). Status is reported in `sandbox.harness`.
- `no_new_privs` is set, core dumps are off, and a parent-death signal kills the run if the evaluator dies.
- If the evaluator runs as root, its work directory goes under /tmp and the submission runs as nobody (65534). The exception is a Python installation not readable by nobody, where it stays root and `uid_drop: skipped` is reported.
- The evaluator makes itself non-dumpable, so same-uid code cannot open `/proc/<evaluator>/fd/1` to inject a verdict (tested). It also becomes a child subreaper.
- The evaluator drops its own directory and `''` (the cwd) from `sys.path`.

## Evaluator health
- Before running a submission, the evaluator recomputes the identity schedules (expects [452, 38, 47]). It also runs the unmodified starting program through the full pipeline as a canary (120 s). A failure there is an evaluator error, never blamed on the submission.
- An evaluator error means exit code 1 plus a JSON line with `valid: false`, null score and a reason starting with "evaluator error". Valid and invalid verdicts both exit 0.
- On SIGTERM the evaluator kills the running submission, cleans up, and reports an evaluator error.
- Several evaluator processes may run concurrently; they share no per-user limits. Scores assume the machine's cores are not oversubscribed by other work.

## Residual risks (not fully defended)
- Without Landlock (old kernel, or a seccomp profile that blocks it) and without root, a submission can write wherever the evaluator's user can: caches in /tmp, or the evaluator's own files. Keep the evaluator and Python read-only to that user, or require `landlock == "enforced"`.
- `/dev/shm` stays writable and is not cleaned, so data could persist across submissions. The relabelled-run bound caps what stored results can gain.
- Below Landlock ABI 6 the submission can signal (kill) the evaluator. That produces an evaluator crash with no verdict, never a score.
- A deliberate cheater could match relabelled transactions back to the originals (graph matching) and replay stored schedules. Per the owner's choice, the only defence is relabelling, not hidden workloads.
- Only writes are restricted, not reads: a submission can read any file the evaluator's user can read.
