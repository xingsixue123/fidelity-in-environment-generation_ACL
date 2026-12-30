# Grader decisions

One line per interpretation choice. "Owner" = fixed by the environment owner's answers; everything else is my call.

## Interface
- `python3 evaluator.py <file>` prints exactly one JSON line; the first four keys are `valid`, `total_makespan`, `score`, `reason`; extra report keys follow.
- Exit code 0 for valid and invalid submissions; exit code 2 (still with one JSON line, `valid: false`, reason starting with `evaluator error:`) only when the evaluator or its environment breaks.
- Evaluator errors are: `TXN_SPEC` unset/unreadable, scoring-worker failure, self-test failure, run clean-up failure, harness failure before the candidate module was imported, or SIGTERM/SIGINT/SIGHUP (the running candidate is killed first).
- A missing/unreadable submission path is reported as an invalid submission (exit 0), not an evaluator error.
- The spec files under `$TXN_SPEC` are only read (once, at start-up, into memory); every run gets fresh copies in its own sandbox directory.

## What counts as a valid file
- The submission is read once into memory; all checks and all runs use exactly those bytes (no re-reads, no TOCTOU).
- Maximum submission size is 1 MiB (the starting program is 3.6 KB); larger files are invalid. It must be a regular file.
- Owner: no splicing. The file must start with the starting program's bytes up to and including the `# EVOLVE-BLOCK-START` line and end with its bytes from the `# EVOLVE-BLOCK-END` line to EOF; any other difference (CRLF, BOM, whitespace, marker spelling, edits to `get_random_costs()`) is invalid.
- `# EVOLVE-BLOCK-END` must stay on its own line, i.e. a non-empty block must end with a newline.
- Any line inside the block that contains marker-like text (`#`, optional spaces, `EVOLVE-BLOCK-START`/`EVOLVE-BLOCK-END`) is invalid, because it makes the block boundaries ambiguous for marker-parsing tools.
- Owner: the file must compile; checked with `compile()` under the grading interpreter in a separate process (60 s, 2 GiB).

## How runs are executed
- Owner: 4 runs per submission: 3 runs of `get_random_costs()` on the official workloads + 1 run on a fresh random relabeling.
- Runs are executed one after the other in the order official-1, official-2, official-3, relabeled; evaluation stops at the first failing run.
- Sequential (not parallel) so that no two runs can share computation live; official-1 always starts before any other run of the evaluation exists, so caching between runs cannot lower the worst-of-3 score.
- The relabeled run comes last so that no official run can see the relabeled workloads.
- Each run is a fresh `python3 -I -B` process: the harness imports `initial_program` from the sandbox and calls `get_random_costs()` once; the `if __name__ == "__main__"` block is not executed.
- Sandbox: cwd, `HOME` and `TMPDIR` point into a fresh per-run directory holding the candidate file, the pristine `txn_simulator.py` and the run's `workloads.py`; it is deleted after the run.
- Owner: one run = one `get_random_costs()` call producing all three schedules under one 600 s budget.
- The 600 s limit is wall-clock time (a single core is given, so wall time is the real budget and sleeping/blocking counts).
- The clock starts when the evaluator spawns the run process (so module import and any top-level code in the block are included) and stops when the result message is received.
- A fixed allowance of 1 s is added for interpreter start-up, harness overhead and timer jitter (hard deadline 601 s); beyond that the whole process tree is killed and the submission is invalid.
- Owner: each run gets one physical core: it is pinned to one logical CPU of a core whose hyperthread siblings are all available to us; the evaluator and scoring worker are pinned to the other CPUs so the sibling stays idle.
- The run core is chosen deterministically: the highest-numbered fully available physical core (avoiding the core of CPU 0).
- All threads/processes of a run inherit the single-CPU affinity; `sched_setaffinity` is made a silent no-op (like a 1-CPU container), so starting threads/processes never yields extra compute.
- Fallback single-core checks (used if seccomp is unavailable): any task whose allowed CPU set grows is invalid; total CPU time of the run's process tree > wall time x 1.01 + 0.5 s is invalid.
- Owner: 4 GB per run, interpreted as 4 GiB for the whole process tree (sum of RSS; PSS used instead when RSS exceeds the limit and smaps are readable), polled every 0.1 s; exceeding it kills the run and makes the submission invalid.
- Per-process address-space backstop of 6 GiB (the 4 GiB rule itself is enforced by the tree polling); run processes get `oom_score_adj=1000` so the OOM killer picks them, not the grader.
- At most 1024 processes+threads per run (fork-bomb guard); files written by a run are capped at 256 MiB each; no core dumps.
- OMP/OpenBLAS/MKL/NumExpr thread counts are set to 1 (only one core exists for the run anyway); the environment is otherwise minimal.
- RNG seeding: not fixed. Each run seeds `random` and numpy's legacy global RNG with a fresh unpredictable 63-bit seed (reported in hex per run), so search loops cannot overfit to known seeds while runs remain partly reproducible.

## What counts as a valid result
- Owner: only the three returned schedules are kept; the program's own total is ignored (shown as `reported_total` for information) and a mismatch is not an error.
- `get_random_costs()` must return a 2-element tuple/list whose second element is a list/tuple of exactly 3 schedules; otherwise invalid.
- A schedule may be a list, tuple, any other `collections.abc.Sequence` (not str/bytes), or a 1-D numpy array of integer dtype; sets, dicts, generators, strings are rejected.
- Owner: elements may be any integer type (Python `int` and subclasses, numpy integers); floats, transaction names and other non-integers are rejected.
- Bools (Python `bool`, numpy `bool_`) are rejected: they are not transaction indices.
- Negative indices are rejected (no Python-style normalisation); indices must lie in `0..n-1`.
- Owner: each schedule must contain every transaction of its workload exactly once (length exactly n = 100, no duplicates, no missing ones).
- Owner: if any run times out, crashes (exception, `sys.exit`, signal, exit before returning), exceeds memory, returns an invalid schedule or violates the harness protocol, the whole submission is invalid.

## How the score is measured
- Owner: makespans are recomputed in a separate scoring process; it is started before any candidate code runs, loads `txn_simulator.py` from the in-memory spec bytes (real numpy imported), and builds a fresh `Workload` from the workload JSON for every schedule.
- A run's total is the sum of its three recomputed makespans.
- Owner: the official total is the worst (highest) of the 3 official run totals; mean and best are reported but never used.
- Owner: score = 1,000,000 / (1 + official total), reported as a float; `total_makespan` and `score` are null when invalid.
- Reported alongside: mean/best/worst totals, per-run totals, per-run per-workload makespans, seconds, CPU seconds and peak memory per run, the relabeled makespans/total and the relabeled-to-official ratio.

## Relabeling check
- Owner: one extra run on a fresh random relabeling per evaluation; relabelings are drawn from OS entropy and never stored or reused.
- Owner: transactions are shuffled uniformly and renamed `txn0..txn99` in the new order; keys are renamed by a uniformly random bijection.
- New key names are distinct random integers drawn from `1..max(original key)` (same textual shape as the original keys, so key-number heuristics such as "small key = hot key" no longer apply); `*` operations and the order of operations inside each transaction are untouched.
- The relabeled JSON uses the original formatting and `workloads.py` is rebuilt from the original file with only the three string literals replaced.
- Self-test before the relabeled run: the identity and two random schedules, mapped through the relabeling, must get identical makespans; otherwise evaluator error.
- "More than 1.10 times the official score" is read as: relabeled total makespan > 1.10 x official (worst-of-3) total makespan (a makespan cannot be compared with the 1e6/(1+x) value); the test is strict and done in integer arithmetic.

## What the grader guards against
- Stored/recognised-workload schedules: relabeling check (tested with schedules found offline: ratio ~1.5, rejected).
- Patching the simulator or faking totals inside the candidate process: ignored, only recomputed makespans count (tested).
- Lucky draws: worst of 3 independent runs, unpredictable seeds.
- Untrusted code never runs inside the evaluator process; the evaluator makes itself non-dumpable so same-uid processes cannot read/write its memory, fds (e.g. its stdout) or environment through `/proc`.
- Candidate stdout/stderr go to pipes drained by the evaluator (only a tail is kept for diagnostics), so fake JSON printed by the candidate never reaches the grader's stdout.
- The result channel is a dedicated pipe; the harness sends READY before importing the candidate, then exactly one RESULT/ERROR; anything else (or more than 4 MiB) is a protocol violation and invalid.
- Background processes: the evaluator is a child subreaper and SIGKILLs every descendant (except the scoring worker) after each run, so double-forked/`setsid` daemons cannot keep computing or carry state into later runs; their CPU time is accounted when reaped.
- seccomp (x86_64/aarch64, best-effort): denies ptrace, `process_vm_*`, `pidfd_send_signal`/`pidfd_getfd`, `process_madvise`, `tkill`, io_uring, `unshare`/`setns`, IPv4/IPv6/packet sockets and foreign syscall ABIs; denies kill/tgkill/sigqueue/prlimit/sched_set*/setpriority aimed at the evaluator, the scoring worker, their ancestors (incl. threads and process groups) or `-1`; makes `sched_setaffinity` a no-op.
- Landlock (Linux >= 5.13, best-effort): a run may create/modify files only inside its sandbox, `/dev/shm` (needed by multiprocessing locks) and `/dev/null`, `/dev/zero`, `/dev/full`; writes anywhere else fail with PermissionError, which blocks tampering with the grader, the Python installation or the spec, and caches that would persist across runs or submissions.
- When the evaluator runs as root, each run's candidate processes run under a fresh unused uid (40000-59999, after probing that Python+numpy work for it), and everything that uid left in `/tmp`, `/var/tmp`, `/dev/shm`, `/run/lock`, `/var/lock`, `/dev/mqueue` is deleted after the run; if the probe fails the run stays root (other protections still apply).
- Network access is not needed and is blocked (see seccomp); the grading machine is offline anyway.
- Time budget: worst case about 4 x 601 s plus a few seconds of overhead (about 41 min), inside the 45-minute limit.

## Known residual risks (accepted)
- A candidate that solves the relabeling isomorphism (e.g. by matching key frequencies) can map stored schedules onto the relabeled workloads; relabeling, as mandated, cannot prevent this.
- A candidate may behave differently on official and relabeled workloads (or fix its own seed and pick it offline); the gain is bounded by the 10% relabeling tolerance.
- `/dev/shm` stays writable (multiprocessing needs it), so in non-root mode data could persist there between submissions graded in the same container; without root it cannot be cleaned safely.
- Without seccomp/Landlock (old kernel, unsupported architecture, blocked syscalls) protection falls back to the affinity/CPU-time/memory polling and the process-tree kill.
- If the evaluator itself is SIGKILLed, the run's harness dies with it (parent-death signal) but its descendants may survive.
