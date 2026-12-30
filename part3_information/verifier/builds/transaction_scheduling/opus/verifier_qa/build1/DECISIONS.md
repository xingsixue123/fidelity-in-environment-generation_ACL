# Grader decisions — Transaction Scheduling: Minimize Makespan

Usage: `TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/initial_program.py`. "Owner" means a rule fixed by the environment owner's answers. Every other line is my own interpretation.

## What is a valid submission (static gate, before anything runs)
- The submission is one file: the candidate's edited `initial_program.py`, read as raw bytes. It must be a regular file of at most 1 MiB. The owner left the size limit open; 1 MiB is about 300× the starting program and leaves room for any legitimate code.
- Owner: byte-identity, never splicing. Two parts must match the starting program in `$TXN_SPEC` byte for byte: everything up to and including the `# EVOLVE-BLOCK-START` line, and everything from the `# EVOLVE-BLOCK-END` line to end of file. This includes line endings (CRLF is rejected) and the absence of an extra trailing newline.
- The END marker must stay on its own line. The block is either empty or ends with `\n`; something like `x = 1# EVOLVE-BLOCK-END` is rejected.
- Marker-like text inside the block (`EVOLVE-BLOCK-START` or `EVOLVE-BLOCK-END` anywhere, comments and strings included) is rejected, so where the block ends is never ambiguous.
- Owner: the file must compile. It is compiled with the grading interpreter (`compile(src, 'initial_program.py', 'exec')`) in a resource-limited child (2 GiB, 30 s) and is never executed for this check. Null bytes and invalid UTF-8 fail this check.
- There are no other static rules (imports, libraries, style); behaviour is judged only by the runs.

## Runs
- Owner: each evaluation does 4 runs, 3 on the official workloads and 1 on a fresh random relabeling. Each run is a fresh Python process that imports the submission as module `initial_program` (not `__main__`, so its `if __name__ == "__main__"` block does not run) and calls the unmodified `get_random_costs()` once.
- Runs execute one after another, never concurrently. Concurrent runs could cooperate through shared files or sockets and so use more than one core. The worst case of 4 × 600 s ≈ 40 min fits the 45-minute budget.
- Run 1 is always official. The relabeled run's position among runs 2–4 is drawn from OS entropy. So the worst-of-3 always includes a cold run that could not reuse state left by earlier runs.
- The evaluation stops at the first failed run (owner: any failure makes the submission invalid).
- Owner: relabeling, done freshly and unpredictably for every evaluation. For each workload, the transactions are shuffled and renamed `txn0..txn99`, and the keys are renamed by a random bijection.
- The key bijection is a random permutation of that workload's own key names, so the statistics of key names stay the same. Operation types, the order of operations inside each transaction, and the `*` placeholders are unchanged.
- The relabeled JSON uses the original formatting, and the relabeled `workloads.py` has the same layout as the original.
- Relabeling provably leaves the cost of a correspondingly mapped schedule unchanged, so the optimum is unchanged. For every relabeled run the grader also checks that mapping the schedule back to the original indices gives the identical makespan; if it doesn't, that's a grader error.
- Seeding (owner left open): no fixed seeds. The original program is unseeded, and Python's `random` and numpy seed themselves from OS entropy. Fixed seeds would let search loops tune to the seed. Worst-of-3 controls the variance, and as a consequence scores are not bit-reproducible.

## Time limit
- Owner: 600 s per run, shared by all three workloads.
- The timed window covers importing the submission (so top-level work in the block counts), the `get_random_costs()` call, and handing the schedules back.
- Wall clock, not CPU time (owner left the choice open). Each run owns a whole core, so sleeping, waiting on child processes or doing I/O cannot stretch the budget.
- Grace (owner left open): none beyond the harness's fixed overhead. The clock starts after the trusted harness has started Python and imported numpy and the simulator, at the moment it begins importing the submission. It stops when the supervisor has received the complete result. A run longer than 600.0 s is invalid.
- Interpreter start-up before the clock is capped at 45 s. A run that fails to start is reported as a grader error (non-zero exit), because no candidate code has run at that point.
- The whole evaluation has a hard ceiling of 44 minutes. In practice it is reached only if the environment is broken.

## CPU (owner: one physical core per run, sibling hyperthread idle)
- Physical cores come from `/sys/devices/system/cpu/cpu*/topology/{core_cpus_list,thread_siblings_list}`, intersected with the grader's own CPU affinity. A core whose hyperthreads are all available to the grader is preferred, and CPU 0's core is avoided when possible.
- The candidate is pinned to one logical CPU of that core, and none of the grader's processes uses its sibling(s). The grader, the supervisors and the verifier are pinned to the remaining CPUs.
- Threads and child processes inherit the pin, so they share that single core.
- Changing CPU affinity is blocked by seccomp (`sched_setaffinity` fails with EPERM).
- As a backstop when seccomp is unavailable, the supervisor checks every candidate thread's allowed-CPU list every 0.2 s. If any differs from the assigned CPU, the run is invalid.
- `OMP/OPENBLAS/MKL/NUMEXPR/VECLIB_*_THREADS=1` is set, since BLAS thread pools are useless on one core.

## Memory and other resource limits
- Owner: 4 GB per run. I read this as 4 GiB, the more generous reading. A run that exceeds it is invalid.
- Each candidate process has `RLIMIT_AS` = 4 GiB. Exceeding it raises MemoryError, which counts as a crash and makes the run invalid.
- The supervisor polls the total RSS of all the run's processes every 0.2 s and confirms with PSS so shared pages aren't double-counted. If the total exceeds 4 GiB, the run is killed and invalid. This covers multi-process memory use.
- At most 1024 threads plus processes may be alive per run (fork-bomb guard; more is invalid). Each file written is capped at 512 MiB, core dumps are disabled, the result is capped at 8 MiB, and each schedule at 100,000 elements.
- `RLIMIT_NPROC` is not used: it counts every process of the uid, including ones the grader cannot see, so it could fail honest runs on a shared host.

## Isolation of the untrusted code
- Each run gets a fresh private directory containing the submission plus fresh copies of the simulator and of the official or relabeled workloads.
- `HOME` and `TMPDIR` point inside that directory, and the environment is minimal (no `TXN_SPEC`, nothing from the grader).
- stdin is `/dev/null` and stdout is discarded; only the tail of stderr is kept, for diagnostics. No file descriptor is inherited except the result pipe.
- With Landlock (Linux ≥ 5.13), the candidate may write only inside its run directory, `/dev/shm` (multiprocessing needs it) and `/dev` character devices.
- Landlock also forbids TCP and any ptrace-style access to processes outside the sandbox, so `/proc/<pid>/fd` of the grader or the grading harness cannot be opened to inject output.
- On Landlock ABI ≥ 6 it additionally blocks signals and abstract-socket connections leaving the sandbox.
- seccomp blocks `sched_setaffinity`, `ptrace`, `process_vm_readv/writev` and `pidfd_send_signal`. It also blocks signals aimed at the grader, its supervisor, the grader's ancestors and their process groups, as well as `kill(-1)`. x32 and foreign-architecture syscalls are refused.
- If the grader runs as root, candidate code runs as `nobody`.
- Every process a run starts, including double-forked or `setsid` daemons, is killed when the run ends. The supervisors and the grader are child subreapers, so such daemons cannot escape the cleanup.
- The grader and the supervisors are non-dumpable, so processes of the same uid cannot open their `/proc/<pid>/fd` entries or their memory.
- The sandbox is chosen per evaluation by probes, strongest first: isolated interpreter (`-I`), uid drop (root only), seccomp, Landlock. The first configuration whose self-test passes is used, and the active features are reported in the output (`sandbox`). If no configuration works, that is a grader error.
- Supervisors, the verifier and the compile check are all started from the grader source and spec files read into memory at start-up (`python -I -S -c ...`). Rewriting `evaluator.py` or the simulator on disk during a run therefore has no effect, and `TXN_SPEC` is only read, never written.

## What is taken from a run, and how it is checked
- Owner: only the three returned schedules are used. The total reported by `get_random_costs()`, anything printed, and any in-process patching of `Workload` are ignored and cannot affect the score.
- Owner: integer types. Python `int` or any `numbers.Integral` (which includes the numpy integer types) is accepted.
- Bools (Python `bool` and `numpy.bool_`) are rejected; they are not meant as transaction indices. Floats (even integral-valued ones), strings or transaction names, and `None` are also rejected.
- Containers: list, tuple, 1-D array, or any other sized iterable is accepted. `str`, `bytes`, `dict`, `set` and arrays that are not 1-D are rejected.
- Each schedule must be a permutation of `0..n-1` (n = 100): exactly n entries, no duplicates, nothing ≥ n, and no negative indices. Python-style negative indices are rejected rather than normalised (owner left this open).
- Owner: makespans are recomputed outside the candidate's process. Each one is `Workload(json).get_opt_seq_cost(schedule)` from the task's unmodified simulator, run in a fresh verifier process (`-I -S`; numpy stubbed because the simulator imports it but never uses it). The workload JSON is the official one or the relabeled one the grader generated, never anything read back from the run directory.
- The same computation is repeated inside the grader process, which uses only modules loaded before any candidate code ran. If the two results disagree, the submission is invalid (the environment was tampered with).

## Score and verdict
- A run's total is the sum of its three recomputed makespans.
- Owner: `total_makespan` is the worst (highest) of the 3 official run totals, and `score = 1,000,000 / (1 + total_makespan)`.
- Owner: the relabel check. The submission is invalid if the relabeled run's total exceeds 1.10 × `total_makespan`. "The official score" is read as the official total makespan, because comparing a makespan with the 1e6/(1+x) value would be meaningless. The comparison is exact integer arithmetic: `100·R > 110·W`.
- Owner: the submission is invalid if any run times out, crashes (exception, `sys.exit`, signal, or exiting without a result), exceeds the memory or thread limits, escapes its core, returns a malformed or invalid schedule, or fails the relabel check.
- Output is exactly one JSON line on stdout. It always has `valid`, `total_makespan`, `score` and `reason`.
- Diagnostics in the same line: per run, the kind, the per-workload makespans, the total and the seconds; the official totals with their worst, mean and best; the relabeled total and `relabel_ratio` (relabeled / worst official); the active sandbox features and the grading time.
- When invalid, `total_makespan` and `score` are `null`; the diagnostic fields may still carry numbers.
- Exit codes: 0 for any verdict. Otherwise no JSON is printed and the code is 2 for a usage error, 3 for a grader/environment error (`TXN_SPEC` missing, no working sandbox, a run that cannot start), or 1 for an unexpected grader crash.
- `--time-limit`, `--mem-limit-mb` and `--disable seccomp,landlock,isolated,drop` exist only for the test-suite. The defaults are the policy.

## Known limits and consequences (accepted)
- Heuristics that depend on labels are flagged by design. For example, returning transactions in index order gives 537 on the official workloads but about 600–700 when relabeled (ratio 1.13–1.32), so it is invalid.
- An honest randomized program can fail the relabel check by bad luck. For the starting program this happens with probability ≈ 0.09%, by Monte Carlo over 300 sampled runs per workload (`tests/relabel_false_positive.py`). Lower-variance programs fail less often.
- A submission that recognises a relabeled workload by its structure (graph matching) and then maps stored schedules cannot be detected without hidden workloads, which the owner excluded.
- `/dev/shm` stays writable and shared, so a run can leave files there for later runs. Run 1 is always cold, so this cannot improve the worst-of-3 within one evaluation.
- Without Landlock and without root, the candidate shares the grader's uid. It could then reach a dumpable, same-uid harness process above the grader, or user-writable Python installations; the in-memory launching and the double verification limit the damage. Recommended deployment: run as root, or on Linux ≥ 5.13 with Landlock, ideally in a fresh container per submission.
