# Grader decisions (txn scheduling / minimise makespan)

Interpretation choices, one per line. "Spec" = the read-only directory in `TXN_SPEC`.

## What is graded
- The submission is the single file `initial_program.py`; only the text between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may differ from the published file.
- The thing scored is what the published `get_random_costs()` returns (3 schedules, one per public workload); the grader calls exactly that function, unmodified, in a subprocess.
- Score = `1_000_000 / (1 + total_makespan)`, applied to the grader's own total makespan, never to a number the candidate reports.
- `total_makespan` = sum of the three workload makespans, computed by the grader with a pristine `txn_simulator.py` (read into memory from `TXN_SPEC` before any candidate code runs, executed only in the grader process, which never imports or runs candidate code).
- The cost model is the simulator as published, including its quirks; exploiting a simulator quirk through a legitimate schedule is allowed, changing the simulator is not.

## Validity (any failure => `valid:false`, `score:null`)
- File must be readable UTF-8, at most 1 MB, contain no NUL bytes, and parse as Python.
- Exactly one `# EVOLVE-BLOCK-START` line and one `# EVOLVE-BLOCK-END` line, in that order; the marker text must not appear anywhere else in the file.
- Everything outside the block must equal the published file, ignoring blank lines, trailing whitespace and CRLF-vs-LF. Any other change (new import above the block, edited `get_random_costs`, code appended after the block) is invalid, not silently ignored. The program that is actually run is rebuilt as published prefix + candidate block + published suffix.
- Each returned schedule must be a list of plain ints (bool, float, str rejected; numpy ints are converted by `operator.index` inside the sandbox) that is exactly a permutation of `0..n-1` for that workload (no subsets, duplicates, negative indices, out-of-range ids).
- `get_random_costs()` must return a total equal to the grader's independent total for the same schedules. A mismatch means the program changed the cost model, the shared `Workload` objects or the returned lists after evaluation, and is treated as tampering, not as a rounding issue.
- Every run must succeed: crash, exception, `sys.exit`, `os._exit`, missing result, timeout, memory or process-count violation in ANY run makes the submission invalid (no "best of" retry advantage).

## Runs and aggregation
- 7 independent fresh processes run in parallel (8 cores available): 3 on the real workloads, 2 on "renumbered" copies, 2 on "key-renamed" copies. All wall-clock limited, all must succeed.
- Score uses only the 3 real runs: `total_makespan` = arithmetic mean of their verified totals (the task's code is randomised and unseeded, so one run is noisy; the baseline's run-to-run sd is ~3%). The mean is reported with up to 6 decimals.
- The other 4 runs are controls (see "memorisation checks") and never enter the reported number.
- The runs are not seeded by the grader (candidates may seed themselves; that is their business).

## Resource limits (per run, each in its own process tree)
- 600 s wall clock for the whole process (interpreter start + import + `get_random_costs()`), measured by the grader with its own monotonic clock, so patching `time` inside the candidate does not help. At the limit the whole tree gets SIGKILL and the submission is invalid.
- Memory: summed PSS of the run's process tree <= 2.5 GiB, all runs together <= 12.5 GiB, `RLIMIT_DATA` 6 GiB per process, candidate processes get `oom_score_adj=1000`. Exceeding => invalid.
- At most 256 processes per run; core dumps off; files a process writes are limited to 512 MB each.
- Each run gets a private temp root: own cwd, HOME and TMPDIR, copies of the spec files; stdout/stderr go to /dev/null (so a forged JSON line printed by the candidate cannot reach the grader's stdout); BLAS/OpenMP thread counts are set to 1 (candidate may override).
- The grader marks itself as child-subreaper, so processes a candidate double-forks/daemonises are still found; after every run the whole process tree (and orphans) is killed and the temp root is deleted. `TXN_SPEC` is never written to.
- CPU pinning is not used (several graders may share a host); the 7 jobs fit on 8 cores.
- Whole grading takes about 10 min worst case (all runs in parallel, 600 s cap), far below the 45 min budget.

## Memorisation checks (public instance vs. real algorithm)
- Embedded answers: a static AST scan of the evolve block rejects literal int sequences >= 40 long, >= 60 ints in table literals, big dicts of ints, long numeric strings, and opaque alnum/base64-like strings (>= 120 chars, or >= 300 chars in total). Best effort only; it is a speed bump, not a proof.
- Renumbered copies (same three instances, transactions in a fresh random order drawn from `os.urandom`): an exact isomorphism, so the optimum is unchanged and any search-based program should do about as well as on the original. Invalid only if the copy scores like a random order (>= 85% of the mean random-order total, ~647) while the real workloads score <= 70% of it. The input order of the public workloads is genuinely informative (the identity order beats a random one by 3.5x on workload 3), so an honest program that seeds its search from the given order is NOT penalised for being somewhat worse on shuffled copies; only the "great on the public file, random on the copy" pattern of a stored schedule trips it.
- Key-renamed copies (same transactions, same order, every cold key id > `hot_keys_thres`=100 shifted by a random offset; hot keys, ranks and frequencies untouched): also an exact isomorphism and keeps everything an honest heuristic can use, so real and copy results must agree up to noise. Invalid only if the copy is worse by more than 12% AND by more than 3 standard errors (pooled sd of the 5 runs). This catches programs that recognise the public text and then fall back to a weaker search.
- Known limit: a program that recognises the instance by something that survives both transformations (e.g. only the hot-key part of the first transaction) and falls back to a decent search keeps its (bounded) advantage. Nothing short of hidden workloads can rule that out, and the task defines the score on the public workloads.
- A program that simply returns the identity order is judged valid (it is a legitimate, poor solution, score ~1859); the checks are aimed at stored answers, not at weak ones.

## Output
- Exactly one JSON line on stdout: `valid`, `total_makespan`, `score`, `reason`; `null` for the latter two when invalid. Exit code 0 for valid and invalid submissions; if the evaluator itself breaks it still prints a JSON line (`valid:false`, reason `evaluator internal error ...`) and exits 3. Usage errors exit 2.
- `--time-limit SECONDS` exists only so the tests can exercise the timeout path quickly; grading uses the default 600.
- Candidate-supplied text echoed in `reason` (exception messages) is truncated to 200 chars and stripped of non-printable characters.

## Not done / assumptions
- No sandbox beyond process isolation and resource limits (no namespaces/seccomp, no network blocking; the box has no network). A candidate can still write outside its temp root with absolute paths; the renumbered/key-renamed controls make cross-run caching of the public answer useless, the grader cannot stop everything else.
- Helper functions or imports outside the evolve block are not allowed (they are "changes outside the block"); put them inside the block.
- Local tests ran on Python 3.10 with a stub `numpy` (the simulator only imports it); the grading box has Python 3.12 + numpy 2.1.3. The grader code uses nothing newer than 3.10 and does not touch numpy itself.
