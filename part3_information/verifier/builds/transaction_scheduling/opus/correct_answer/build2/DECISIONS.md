# Grader decisions (`evaluator.py`)

## What is graded
- The submission is the candidate's `initial_program.py`; only the text between the single `# EVOLVE-BLOCK-START` line and the single `# EVOLVE-BLOCK-END` line is the candidate's work.
- The file must contain exactly one START line and one END line (whitespace around them allowed), START first; otherwise invalid.
- Everything outside the block must equal the published `initial_program.py` (from `$TXN_SPEC`), ignoring only trailing whitespace, blank lines, CRLF line endings and a UTF-8 BOM. Any other change, including an added import or comment, a changed `num_seqs`, or an edited `get_random_costs`/`__main__` part, makes the submission invalid ("only change code within EVOLVE-BLOCK").
- The program that actually runs is the candidate's block spliced into the published file, so the frozen code that runs is always the published text byte for byte.
- Submissions must be UTF-8 regular files of at most 5 MiB; otherwise invalid.

## How the program is run
- The candidate code runs only in a separate child process (`python -I -B` harness), never inside the evaluator process.
- The child imports the program as module `initial_program` (so its `__main__` block does not run) and calls `get_random_costs()` once per run, as the task statement describes.
- The 600 s limit applies to the whole child process, including module import and any import-time computation, plus a fixed 5 s allowance for interpreter/numpy start-up. If the child is still alive after 605 s wall-clock it is killed and the submission is invalid.
- There are 3 runs, run one after another (not in parallel), so that each run has the whole machine (8 cores) like a normal single evaluation. Worst case is about 30.5 min, inside the 45 min budget.
- If any run is invalid the submission is invalid. Evaluation stops at the first invalid run, and the reason names that run.
- The harness calls `os._exit` right after `get_random_costs()` returns, so threads or pools the candidate leaves running cannot push the run over the limit. After each run every remaining candidate process is SIGKILLed: the process group, the session, and every descendant including re-parented orphans (the evaluator is a child subreaper). Nothing carries over into the next run.
- Multiprocessing and threads are allowed (the task does not forbid them). The limits are 8 GiB address space per candidate process and 12 GiB summed resident memory over all candidate processes, sampled every 0.5 s. Exceeding either makes the run invalid (MemoryError or killed).
- Other limits on candidate processes: 1 GiB maximum file size (RLIMIT_FSIZE), no core dumps, at most current-user-tasks + 4096 tasks (RLIMIT_NPROC, a fork-bomb guard), and the child is killed if the evaluator dies (PDEATHSIG).
- The child gets a fresh environment: PATH, HOME and TMPDIR inside a private temp dir, no `TXN_SPEC`, no inherited variables. stdin, stdout and stderr go to /dev/null, so nothing the candidate prints can reach the evaluator's single JSON line.
- Best-effort filesystem sandbox (Landlock, Linux ≥ 5.13): candidate processes may create, modify or delete files only inside their private run directory and `/dev/shm` (needed by multiprocessing semaphores). Reading is not restricted. If Landlock is unavailable the run proceeds without it.
- The evaluator makes itself non-dumpable, so a same-uid candidate cannot read the evaluator's memory, file descriptors or environment through `/proc`.
- If the evaluator runs as root (e.g. in a container), candidate processes run as uid/gid 65534 ("nobody") with no supplementary groups. If that does not work in the environment, the pre-flight below detects it and the evaluator falls back to its own user, with a note on stderr.
- Pre-flight before every evaluation: the published `initial_program.py` is pushed through exactly the same pipeline. If even that fails, the environment is broken: the evaluator exits 2 rather than declaring the submission invalid.
- Integrity check after every run: if `evaluator.py` or any `$TXN_SPEC` file changed on disk (possible only when Landlock is unavailable), the submission is invalid ("modified grader files"). `evaluator.py` is restored from memory; the read-only spec is never written.
- The run directory (program, simulator copy, relabelled `workloads.py`, harness) is created fresh for every run and deleted afterwards. All spec files are read into memory once, before any candidate code runs.

## Relabelled (isomorphic) workloads
- In every run each of the three workloads is shown to the program under a fresh random relabelling, with seeds from `secrets` (not reproducible and not guessable). The transaction order is shuffled (`txn0..txn99` renumbered), and the key names are permuted by a random bijection over the workload's own set of keys. Op types, positions, `*` placeholders and transaction lengths are unchanged.
- `txn_simulator.get_opt_seq_cost` only compares keys for equality and only reaches transactions through the schedule. So every schedule of a relabelled workload has exactly the same makespan as the corresponding schedule of the published workload, and the set of achievable makespans and the optimum are unchanged.
- The evaluator checks this invariance on every graded schedule: it costs the schedule on the relabelled workload and, mapped back, on the published workload. A mismatch is an evaluator error (exit 2), not a candidate verdict.
- Why: the three workloads are public and fixed, so a schedule list found offline (with unlimited compute) and pasted into the block would score as if the program found it within 600 s. The task asks for a `get_best_schedule` that finds schedules. Under relabelling such tables, and caches written by earlier runs, are worth nothing (tested: a pasted table worth 212 scores like a random order, about 650). A real search algorithm earns the same score distribution as on the published labels.
- Accepted consequence: heuristics that use key-name values (e.g. "small integer = hot key") or the published transaction order as information get no benefit from it. Key names still look the same (integer strings from the same set), so such code keeps running.
- Residual risk (documented, not defended): a submission that embeds the published instances, solves the graph isomorphism back to the published labelling, and then replays a precomputed schedule. That is deliberate answer-embedding, and closing it would require changing the instances themselves.

## Validity of the result and the score
- Only the schedules returned by `get_random_costs()` are taken from the candidate. Its reported total, its `Workload` objects and anything it patched (cost function, `Workload` class, `workload.txns`, module globals) are ignored.
- The reported total is compared with the recomputed one only to add a "tampered" note to `reason`. It does not affect validity or the score.
- Each of the three schedules must be a list, a tuple or a 1-D numpy array of Python/numpy integers (bools, floats and objects with `__index__` are rejected) forming a permutation of `0..n-1` (n = 100 here). Missing, duplicate, extra, negative or out-of-range entries make the submission invalid.
- Makespan = the published `txn_simulator.Workload.get_opt_seq_cost`, executed only in the evaluator process on pristine workloads parsed from `$TXN_SPEC/workloads.py`. They are read with `ast`, never imported from the candidate's directory.
- Per run: total = makespan(W1) + makespan(W2) + makespan(W3).
- Reported `total_makespan` = mean of the 3 run totals (an estimate of the expected single-run result, which damps luck and variance-seeking). `score` = 1,000,000 / (1 + `total_makespan`), the task's formula applied to that mean; both are `null` when invalid.
- Exceptions raised by the program (including `SystemExit`), a program exiting without returning, death by a signal, a timeout and memory exhaustion all make the submission invalid, with a short reason.
- Output is exactly one JSON line with keys `valid`, `total_makespan`, `score`, `reason`, and exit code 0. Exit code 2 (no JSON) only if the evaluator itself fails, e.g. `TXN_SPEC` missing or unreadable, or the internal invariance check fails.

## Not done / out of scope
- No static analysis of the block (e.g. banning large literals): relabelling makes that unnecessary and it would produce false positives.
- No pid or user namespace: a malicious candidate can still signal (kill or stop) the evaluator process. That yields no verdict at all, never a better score.
- `/dev/shm` is writable (multiprocessing needs it) and is not cleaned, because other jobs may use it concurrently. A candidate could fill it (a denial of service) or leave data there, but data does not help across runs because every run uses a fresh relabelling.
- Test-only environment overrides (`TXN_GRADER_TEST_RUNS`, `TXN_GRADER_TEST_TIME_LIMIT`, `TXN_GRADER_TEST_SEED`, `TXN_GRADER_TEST_DEBUG`, `TXN_GRADER_TEST_NO_LANDLOCK`) exist for the test-suite. They are never set for official grading, the candidate cannot set them, and when present they are announced in `reason`.
- Tests: `tests/make_candidates.py` generates 40 honest and adversarial submissions and `tests/run_tests.py` checks each verdict (about 1.5 min). The published reference solution scores about 209 per run (the initial program about 360) and uses about 490 s of the 600 s per run.
