# Grader decisions (one per line)

## What is evaluated
- The submission is the whole `initial_program.py`; only the text between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may differ from the published file in `$TXN_SPEC`.
- The program is evaluated exactly as published: import it (as module `initial_program`, so its `__main__` block does not run) and call its own `get_random_costs()`, with pristine copies of `txn_simulator.py` and `workloads.py` next to it.
- The first element returned by `get_best_schedule` (its self-reported makespan) is ignored, as `get_random_costs()` ignores it; only the returned schedules matter.
- No static ban on imports or techniques (numpy, multiprocessing, threads, `os` etc. are all allowed). The only limits are the published time limit and the machine.

## Validity (any failure gives `valid: false`, score `null`)
- File must be a regular file of at most 5 MB, valid UTF-8 (an optional BOM is ignored), with no NUL bytes, and it must parse.
- There must be exactly one line `# EVOLVE-BLOCK-START` and exactly one line `# EVOLVE-BLOCK-END`, in that order (a second marker, even inside a string, makes the file invalid).
- Code outside the block must equal the published code after normalising line endings, trailing whitespace and blank lines. Comments outside count, so encoding cookies and added imports are rejected.
- AST check: the first 3 top-level statements must be the published imports and the last 2 must be the published `get_random_costs` and `__main__` guard. This catches a decorator or line continuation placed at the end of the block to hijack `get_random_costs`.
- Every run must finish within the time limit and return `(total, [s1, s2, s3])`.
- Each schedule must be a permutation of all transaction ids `0..n-1` of its workload: every transaction exactly once, so no duplicates, omissions, negative or out-of-range ids.
- Schedule entries must be integers. Python ints and numpy integers are accepted, bools and floats are rejected, and lists, tuples and arrays are all accepted.
- The total reported by the candidate's own `get_random_costs()` must equal exactly the reference simulator's makespan sum for the returned schedules. A mismatch means the cost model or workloads were tampered with (monkeypatching `Workload`, rebinding `WORKLOAD_n`, mutating `workload.txns`, a forged result), and the submission is invalid rather than silently rescored.
- All runs must succeed: one crash, timeout or invalid output in any run invalidates the submission. Otherwise a program could fail on purpose in the probe run.
- Memorisation rule: if the probe run's W1 makespan exceeds 1.2 × (the worse W1 makespan of the two published-order runs) + 10, the submission is invalid. Its schedule is memorised for the published instance, not computed from the workload it is given.

## Score
- Makespans are never taken from the candidate: every schedule is re-costed with the reference `txn_simulator.Workload`, loaded from `$TXN_SPEC` before any candidate code runs.
- 3 sequential runs (worst case 3 × 605 s ≈ 30 min, inside the 45 min budget); each run gets the whole machine, so multi-process programs are not penalised.
- `total_makespan` is the median of the 3 run totals (W1 + W2 + W3, recomputed). `score = 1_000_000 / (1 + total_makespan)`, as published.
- Median rather than best: luck in one run cannot be harvested. Median rather than mean: one anomalous run cannot dominate.
- Two runs use the published workloads verbatim. The probe run (at a secret random position) uses W1 with its transactions listed in a secret random order (`txn{i}` = original `txn{perm[i]}`), with W2/W3 verbatim.
- The probe is the same instance relabelled. Its schedule is mapped back to the original ids and re-costed on the original W1 (identical makespan, asserted for every run), so it counts in the median like any other run.
- A deterministic program (fixed seed) gets exactly its literal published-workload total, because the two published runs agree and are therefore the median.
- Why only W1 is reordered: W1's given order is no better than random (makespan 452 vs ~431 average), while the W2/W3 orders are near-optimal (38/47 vs ~52/~169 random). Reordering W2/W3 would penalise legitimate "keep the arrival order" heuristics.
- Why keys are not renamed: renaming would penalise heuristics that use key ids. Reordering transactions alone already breaks schedules memorised by index.
- Threshold 1.2× + 10 is based on 200 measured runs of the published greedy: W1 on the published order gave 229–278 (mean 253.4) and on shuffled orders 224–278 (mean 254.1), i.e. the same distribution. Even the luckiest published run (229) gives a threshold of 284.8, above every shuffled result seen. Returning the input order gives 452 on the published order vs ~431 on the probe, which is not flagged. A memorised W1 schedule (182) with the published greedy as fallback (~254) exceeds 228.4 and is caught.

## Time limit
- 600 s wall clock covers module import plus `get_random_costs()`, so work done at import time counts. There is a 5 s grace for interpreter start-up; the evaluator measures the time and kills the run at the limit.
- Exceeding the limit in any run means the submission is invalid.

## Untrusted-code isolation (defence in depth; the verdict never depends on trusting the child)
- Each run uses a fresh private temp dir and a separate `python3 -I -B` process. The child gets a minimal environment (no `TXN_SPEC`), with `HOME`/`TMPDIR` inside the run dir, stdin `/dev/null`, and stdout/stderr drained into a bounded buffer that goes only to the evaluator's stderr.
- The child is given the evaluator's `sys.path` minus the evaluator's own directory, so numpy resolves the same way and planted modules cannot be picked up.
- Rlimits: address space 12 GiB, file size 1 GiB, no core dumps, process count = current + 4096.
- When `unshare` works, the run is in its own user and PID namespace, so the candidate cannot see or signal the evaluator. Otherwise it gets a new session, the evaluator acts as child subreaper, and the process group and all orphans are killed after every run.
- A supervisor process (namespace init) runs the candidate in a child, so the candidate is never PID 1. Default SIGTERM/SIGINT are restored, because `unshare` leaves them ignored, which would otherwise make `multiprocessing.Pool` hang.
- A lifeline pipe makes the candidate's process tree kill itself if the evaluator dies.
- When Landlock is available, the child may write only in its run dir, `/tmp`, `/var/tmp` and `/dev/shm` (needed by multiprocessing), plus device files. On Landlock ABI ≥ 6 it also cannot signal processes outside its sandbox. Any setup failure falls back to no Landlock rather than breaking honest runs.
- The evaluator makes itself non-dumpable, so the child cannot ptrace it or open `/proc/<evaluator>/{mem,fd,environ}` (for example to forge its stdout or read the probe permutation).
- All evaluator modules are imported before candidate code runs.
- The result file is opened with `O_NOFOLLOW|O_NONBLOCK`; it must be a regular file of at most 4 MB of JSON, and every field is re-validated (FIFO or symlink tricks are rejected).
- stdout always carries exactly one JSON line with exactly the keys `valid`, `total_makespan`, `score`, `reason`. Prints from the reference simulator are redirected.

## Evaluator errors
- If task files are missing, the spec self-test fails (identity-order makespans must be 452/38/47, workload sizes 100, and the fingerprint of the published outside-block code must match), or an internal error occurs, the evaluator prints `{"valid": false, ..., "reason": "evaluator error: ..."}` and exits with code 2. A missing or unreadable submission is an invalid submission (exit 0).

## Known residual risks (accepted)
- Some memorisation is not caught:
  - a program that maps the reordered W1 back to the published one by matching transaction strings;
  - memorised W2/W3 schedules, since their order is kept;
  - memorisation with a strong fallback (it gains little over honest search).
- State persisted across the 3 runs through `/tmp` or `/dev/shm` (left writable for compatibility).
- A lucky fixed seed keeps its literal value.
- Without namespaces, a deliberately hostile child can still SIGKILL the evaluator, which then produces no verdict. Deploy one sandbox per submission and treat missing output as a failure.

## Test-only knobs (not for production)
- `TXN_EVAL_TIME_LIMIT=<s>` overrides the 600 s limit. `TXN_EVAL_NO_NAMESPACE=1` forces the no-namespace path.
