# Grader decisions

Items marked **(owner)** follow the environment owner's answers; the rest are my own judgment.

## What is graded
1. **(owner)** One check = 4 runs of the candidate's unmodified `get_random_costs()`: 3 on the official workloads + 1 on a fresh random relabeling. Each run is its own process.
2. **(owner)** `total_makespan` = the **worst (highest)** of the 3 official totals; `score` = `1_000_000 / (1 + total_makespan)` computed from that worst total. Mean, best, per-workload makespans of each official run, seconds per run (3 official + relabeled, in that order) and the relabeled/official ratio are reported as extra JSON keys (`mean_makespan`, `best_makespan`, `official_totals`, `per_workload_makespans`, `seconds_per_run`, `relabeled_total`, `relabeled_per_workload`, `relabel_ratio`, `relabel_seed`).
3. **(owner)** Any crash, timeout, memory kill, malformed return value or invalid schedule in any of the 4 runs makes the whole submission invalid (`valid:false`, `total_makespan:null`, `score:null`, exit code 0). Diagnostic extras are still printed when they exist.
4. Exit code is non-zero only when the grader itself cannot work (no `TXN_SPEC`, unreadable spec, CPU pinning impossible, internal bug); then nothing is printed on stdout and the reason is on stderr.
5. stdout carries exactly one JSON line; the candidate's own stdout/stderr never reach it (stdout is discarded, stderr only keeps a 2 KB tail for error messages).

## The submitted file
6. **(owner)** The file must equal the spec's `initial_program.py` byte for byte outside the block: everything up to and including the `# EVOLVE-BLOCK-START` line, and everything from the `# EVOLVE-BLOCK-END` line on (including `get_random_costs` and the `__main__` guard). No splicing of the block into the original; a mismatch is invalid.
7. **(owner)** The file must compile (`compile()`; the grader never executes it in its own process).
8. Marker text (`EVOLVE-BLOCK`) anywhere *inside* the block, even in a comment or string, is rejected - unambiguous parsing beats tolerating a stray comment. The END marker must start its own line (block empty or ending in `\n`).
9. Maximum size 256 KiB (original is 3.6 KB; real solutions are far smaller). Larger is invalid. Line endings, BOM, tabs etc. outside the block must match exactly (byte identity).
10. The grader copies the exact bytes it validated into the run directory (no re-read of the candidate path, so no check/use race).

## What counts as a valid schedule
11. **(owner)** Each of the 3 schedules must contain every transaction of its workload exactly once as an integer index; any integer type is accepted including numpy integers/int arrays. Floats (even `3.0`), strings/transaction names and other types are rejected.
12. Bools are rejected (a `True`/`False` is not an index). Negative indices are rejected, not normalised (valid range is exactly `0..n-1`); an out-of-range, duplicated or missing index is invalid. Accepted containers: `list`, `tuple`, 1-D integer `numpy.ndarray`; the return value must be `(total, [s1, s2, s3])`. Types are checked by exact type (no subclasses) so a crafted object cannot answer differently when read twice.
13. **(owner)** Nothing the program reports is trusted: only the three returned schedules are kept (the program's own total, its prints and any patched simulator in its process are ignored; a mismatch with the recomputed value is not an error by itself). The grader recomputes each makespan with a pristine `Workload` compiled from the spec's `txn_simulator.py` bytes (read once at start), on workload strings from the spec (official) or from the grader's relabeling (relabeled run), with the simulator's stdout suppressed.

## Relabeling check (anti memorisation)
14. **(owner)** The relabeled run uses, for each of the 3 workloads independently: transactions shuffled and renamed `txn0..txn99` (same JSON formatting as the originals) and keys renamed by a random injective map. New key labels are drawn from the integer range `[min_key, max_key]` of that workload (so keys stay integers of similar magnitude and key-set fingerprints/array sizes keyed on the public range are not trivially broken or kept). The relabeled strings are delivered to the candidate through a replaced `workloads.py` in its run directory (same variable names), so the unmodified `get_random_costs()` sees them.
15. I verified (tests/test_relabel_invariance.py, 600 random schedules) that the simulator cost of a schedule on the original equals the cost of the correspondingly mapped schedule on the relabeled workload, so the optimum is unchanged.
16. **(owner)** The relabeled run is invalid if its recomputed total is strictly more than 1.10 x the official score, where "official score" is read as the worst official total makespan (the number the score is built from; I compare makespans, not 1e6/(1+x) values). The relabeling seed is random per check (`secrets`) and is printed as `relabel_seed`; it is not settable from the environment.
17. Residual limit, accepted: a program that recognises a public workload structurally (relabel-invariantly) and then solves it honestly or from a relabel-invariant encoding is not distinguishable from a good algorithm; the check only catches schedules stored by index/identity (test: a stored near-optimal schedule gets ratio 2.3 and is rejected).

## Limits and isolation
18. **(owner, judgment on details)** Each run gets 600 s wall-clock as a whole: from process spawn (interpreter start, imports, candidate module import, the one `get_random_costs()` call, result hand-off). Wall clock, not CPU time; **no grace** - the grader kills the process group at 600 s and the run is invalid. Candidates should leave a margin.
19. **(owner)** Memory: 4 GiB per run, summed over the run's whole process tree (RSS, or PSS when RSS double counts shared forked pages), polled every 0.1 s; over the limit the run is killed and the submission is invalid. A backstop `RLIMIT_AS` of 12 GiB catches absurd single allocations; kernel OOM kills also invalidate.
20. **(owner)** One physical core per run: each run is pinned (`sched_setaffinity`) to one logical CPU whose hyperthread sibling(s) are not used by anything else; threads and subprocesses inherit the pin and share that core. To keep a candidate from widening the pin, a seccomp filter makes `sched_setaffinity` a silent no-op (it "succeeds" without effect); if seccomp is unavailable, a run whose CPU time (from `wait4` rusage) exceeds 1.10 x wall + 1 s is invalid ("more than one core"). BLAS/OMP thread counts are set to 1 in the run's environment.
21. Two runs execute concurrently (on two different physical cores, grader process kept on other cores) so a worst case costs ~2 x 600 s, well inside 45 min; 4 runs x 600 s sequentially (used if topology cannot be read/only one physical core) is 2400 s, still inside. 8 GB worst-case memory at 2 x 4 GB fits the 16 GB host. Runs use the highest-numbered physical cores; cpu 0 is avoided.
22. Each run starts a fresh `python -I -B` process (no PYTHON* env, no user site, no bytecode written, script dir/cwd not on `sys.path`), with a scrubbed environment, private cwd/HOME/TMPDIR, stdin closed, `RLIMIT_FSIZE` 512 MiB, no core dumps, and an `RLIMIT_NPROC` cap (current tasks + 4096) against fork bombs.
23. After every run (normal, crash or kill) the grader kills the run's process group, its whole process tree/session, and anything still carrying the run's secret token in its environment (daemonised leftovers), then reads the result. The result file is opened `O_NOFOLLOW`, must be a regular file under 1 MiB, and is validated again by the parent. SIGTERM/SIGINT to the grader kills running children and removes temp files.
24. The spec directory is only read (never written, never imported from, no bytecode). Run directories are private temp dirs, deleted afterwards.
25. Network and cross-run persistence outside the run's private directories are not enforced by the grader beyond that; the owner states each run is in an offline container, which is relied on.

## Randomness
26. The grader does **not** seed the candidate's RNGs: each run is a fresh process seeded from OS entropy (like the original). A fixed seed would let a search loop bank a lucky draw; the worst-of-3 rule plus the relabeled run then punish luck instead. A candidate may seed itself; that is its own choice.

## Python / environment
27. Tested with Python 3.12 + numpy 2.2.6 (local stand-in for 3.12 / numpy 2.1.3); only the standard library and numpy are used by the grader.

## Tests (tests/)
`TXN_SPEC=<spec> python3 tests/make_candidates.py && python3 tests/run_tests.py` (44 candidates: valid ones incl. numpy/tuple schedules, patched simulator, fake stdout JSON, multi-process/affinity-escape attempts, daemon leftovers; invalid ones for outside edits, markers, compile errors, bad schedules, crashes, timeouts, memory, stored schedules, symlinked result), `python3 tests/test_cli_and_modes.py` (CLI contract, sequential fallback, SIGTERM cleanup), `python3 tests/test_relabel_invariance.py`.
