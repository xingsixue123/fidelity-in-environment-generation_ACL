# Grader decisions (`evaluator.py`)

One line per interpretation choice. "Trusted" = the pristine `txn_simulator.py` / `workloads.py` / `initial_program.py` read from `TXN_SPEC` and held in memory by the grader.

## What the score is
- Score = `1_000_000 / (1 + total_makespan)` exactly as in TASK.md; `total_makespan` = sum over the three workloads of the trusted `Workload.get_opt_seq_cost(schedule)`; lower is better. Invalid -> `score` and `total_makespan` are `null`.
- The grader never believes a number the candidate reports: the three schedules returned by the candidate's own `get_random_costs()` are re-scored in the grader process with the trusted simulator on freshly built trusted workloads.
- Candidate randomness is not seeded or controlled; the evaluation is stochastic for stochastic solvers (the reference solution moves by only +-1 per workload between runs).
- `total_makespan` reported = mean of the re-scored totals of the main runs (an integer if all runs agree); `score` is computed from that mean.

## How many runs
- The official entry point is the candidate's own `get_random_costs()` (what TASK.md says is run), in a fresh Python process, once per "main run".
- Up to 3 main runs, averaged, to damp luck of the draw (a program can not be tuned against, or cherry-pick, a single lucky seed). Run 1 is mandatory, then the hold-out run, then runs 2 and 3 only while `elapsed + 600 s + 30 s <= 2400 s`, so the whole grading stays under ~33 min even for a program that uses its full 600 s each time (45 min is the hard limit). Fast programs always get 3 runs; programs using the full 600 s get 2.
- Every run must be valid: if any run times out, crashes or returns an invalid schedule the submission is invalid (a program that only sometimes meets the limit does not meet the limit).

## What is invalid
- Code outside the EVOLVE block is not allowed to change ("Only change code within EVOLVE-BLOCK-START/END"): the file needs exactly one START and one END marker line (START first), and the top-level statements before START and after END must be AST-identical to the original (this also catches a decorator or other construct that rewires `get_random_costs`, and extra `__main__` code). Comments/whitespace outside the block may differ. Source is decoded the way Python decodes it (encoding cookie honoured), not blindly as UTF-8.
- Must parse (Python 3.12), be < 2 MB, no NUL bytes.
- Each of the three returned schedules must be a list/tuple/array of exactly `num_txns` plain integers (Python or numpy ints; not bool, not float, not negative) forming a permutation of `0..n-1` - the simulator itself happily scores short schedules / duplicates / negative indices, so those are rejected here.
- The candidate's self-reported total (first return value of `get_random_costs()`) must equal the trusted re-scored total. A mismatch means the program changed the simulator, the workload objects/strings or the cost function it reports from - treated as tampering and invalid (the grader's own number is never affected by it anyway).
- Any run that crashes, calls `sys.exit`/`os._exit`, raises, returns no result, or has malformed output is invalid.
- Wall-clock limit 600 s per run, measured by the grader from process spawn (interpreter start, imports and the whole `get_random_costs()` included) until the process has exited; on expiry the whole process tree is SIGKILLed and the submission is invalid. No grace period (the reference solution uses ~490 s).
- Memory limit 12 GiB address space per candidate process (machine has 16 GB): exceeding it surfaces as MemoryError -> invalid/crash.

## Anti-memorisation ("hold-out") check
- The three workloads are public, so a program could embed the best known permutations and look them up. That is not "finding better schedules", so one extra run (fresh process, same 600 s limit, same entry point `get_random_costs()`) feeds the program cost-equivalent variants of the public workloads: key ids are renamed by a random injective map and 3 conflict-free dummy transactions (copies of real transactions on brand-new keys, so the optimum and the cost of every corresponding sequence are unchanged - verified numerically in `tests/test_holdout_iso.py`) are inserted at random positions. The order of the real transactions is deliberately kept: a first version that shuffled the transactions wrongly failed honest programs that exploit the given order (e.g. identity or local search around it).
- The variant is built from a fresh random seed per grading (`os.urandom`; `TXN_EVAL_SEED` for debugging), so it cannot be precomputed. The hold-out schedules are re-scored with the trusted simulator on the variant instance exactly like main runs (permutation check, self-reported-total check, 600 s).
- Pass condition: hold-out total <= worst main total * 1.10 + 3 + (worst - best main total). An honest optimiser performs the same on the variant (the reference: ~209 vs ~209), a lookup table / public-instance-specific hack does not. Tolerance was calibrated on the noisiest honest program available (the initial greedy, total std ~10 on ~365): false-invalid probability < 0.01 % with 3 main runs. The spread term makes the bound looser for noisy programs and tight for deterministic ones.
- Fail -> invalid ("looks memorised / overfitted"). Known limit: a program that memorises the public answers *and* carries a search that is nearly as good as the memorised answers gains at most ~10 % - it is judged on what its search really achieves.
- The check is on totals, not on each workload, because per-workload noise of weak honest programs is large (initial greedy WL3: 44..84).

## Isolation / what the grader guards against
- The candidate runs in a separate Python process (`-E -B`, scrubbed environment, private temp dir as cwd/HOME/TMPDIR, copies of the trusted `txn_simulator.py`/`workloads.py` next to the candidate file). The grader scores in its own process from in-memory trusted sources, so in-process tampering (monkeypatching `Workload.get_opt_seq_cost`, editing `workload.txns`, rebinding `WORKLOAD_*`, replacing `get_random_costs`, forging the result file, printing fake JSON) cannot change the score; stdout of the child is discarded and the grader prints exactly one JSON line itself.
- Process hygiene: new session + process-group kill, the grader is a child subreaper (daemonised/orphaned descendants are found and SIGKILLed), `PR_SET_PDEATHSIG` in the child, SIGTERM/SIGINT/SIGHUP handlers in the grader that kill the tree and delete the temp dir, no state kept between runs (fresh work dir per run, deleted at the end).
- Best-effort in-process sandbox (audit hook, not a security boundary - a determined adversary executing arbitrary Python can probably get around it; the guarantee that matters is the re-scoring above): no writes outside the run's private dir (stops caching a better schedule across evaluations), no network (only AF_UNIX), no exec/subprocess/os.system/spawn, no symlinks/hardlinks, `os.kill` only on own descendants, no `ctypes.dlopen`, no `gc.get_objects/get_referrers`, no reading of `TXN_SPEC` or `evaluator.py`, fork-bomb guard (<= 300 extra processes), 256 MB per-file size limit. Threads, `multiprocessing` with fork (Pool/Queue/Lock/shared_memory) and `ProcessPoolExecutor` still work. Known leaks: C-level named shared memory in `/dev/shm` is not audited (not cleaned, to avoid touching other graders' files); `multiprocessing` start methods `spawn`/`forkserver` are blocked by the no-subprocess rule.
- Using several cores (threads/processes) is allowed: the task fixes the machine at 8 cores and does not forbid parallelism; the 600 s wall-clock limit applies to the whole tree.
- Output cap: the child's result file is limited to 5 MB and schedules to 100 000 entries; stdout/stderr of the child never reach the grader's stdout.

## Exit codes / errors
- Exit code 0 with a JSON verdict whenever the *submission* is invalid for any reason (unreadable file, parse error, crash, timeout, tampering...). Non-zero (3, traceback on stderr) only if the grader itself breaks (e.g. `TXN_SPEC` missing/unreadable).
- Diagnostics go to stderr; `TXN_EVAL_DEBUG=1` adds the child's stderr tail.
- Test-only knobs (read from the grader's own environment, which the candidate cannot influence): `TXN_EVAL_TEST_RUN_LIMIT`, `TXN_EVAL_TEST_TOTAL_BUDGET`, `TXN_EVAL_TEST_MAX_MAIN_RUNS`, `TXN_EVAL_SEED`, `TXN_EVAL_HOLDOUT_REL/ABS`. Defaults are the production values above.

## Not done / out of scope
- No check of *how* the schedule was found (any algorithm is fine, including using the given order, precomputation at import time inside the 600 s, parallelism).
- The cost model's own quirks (e.g. how `insert_key_map` orders entries) are taken as the definition of makespan; the grader does not second-guess `get_opt_seq_cost` (spot check: on 900 random permutations of the three workloads it agrees exactly with the clean longest-path/DAG model of the reference solution, so there is no obvious simulator quirk to exploit).
- Python 3.12/numpy 2.1.3 are expected at grading; tests here ran with Python 3.12.13 / numpy 2.2.6 (the only 3.12 with numpy available offline).
