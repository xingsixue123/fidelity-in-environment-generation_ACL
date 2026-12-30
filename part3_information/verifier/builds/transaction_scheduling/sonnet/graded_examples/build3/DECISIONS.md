# Grader decisions (`evaluator.py`)

## What is graded
- The submission is judged by running its own `get_random_costs()` exactly as the task says (imported as module `initial_program`, `__main__` block not run), under a 600 s limit.
- Score is the task formula `1_000_000 / (1 + total_makespan)`, returned unrounded; `total_makespan` is the integer sum of the three per-workload makespans.
- The makespan is NEVER taken from the submission: the three returned schedules are re-scored by the grader with a pristine copy of `txn_simulator.py` / `workloads.py` read from `$TXN_SPEC` (loaded into memory before the candidate runs).
- Only the schedules come back from the candidate process (as JSON); everything else it prints, returns or patches is ignored.

## What counts as valid
- File must be readable UTF-8 (no NUL bytes, <= 8 MiB) and parse as Python.
- `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` must each appear exactly once (anywhere in the file, even inside strings/comments), as their own lines, in that order.
- Everything outside the block must equal the original `initial_program.py` (ignoring blank lines, trailing whitespace, CRLF vs LF, a BOM); any other change, including comments, imports, or a changed `get_random_costs`, is invalid ("only change code within EVOLVE-BLOCK").
- The top-level AST outside the block must also match the original and no top-level statement may straddle a marker (catches a decorator/open-bracket opened in the block that captures `get_random_costs`).
- `get_random_costs()` must return without raising and give a pair `(total, schedules)` with exactly 3 schedules; `total` must be a real number (not bool).
- Each schedule must be a list of exactly `num_txns` (=100) ints that is a permutation of `0..num_txns-1`: no missing, repeated, out-of-range, float, str or bool entries (int-like objects with `__index__`, e.g. numpy ints, are accepted and converted).
- The `total` the candidate reports must equal the grader's independent recomputation (tolerance 1e-6); a mismatch means the cost model or workload data was tampered with (patched `get_opt_seq_cost`, mutated `workload.txns`, swapped `Workload`, ...) and is INVALID rather than silently re-scored.
- Candidate exceptions, `sys.exit`, `os._exit`, crashes/signals, MemoryError (12 GiB address-space cap), no result file, an oversized (>16 MiB) or non-regular result file are all invalid.
- Speeding up or caching the cost function in the block is fine as long as it returns the same numbers (the grader recomputes anyway).
- Hard-coding / pre-computing schedules for the three fixed public workloads is NOT penalised: the task defines the benchmark as these three workloads and the schedule is scored by its true makespan; no hidden-workload generalisation test is run.
- Using several cores/processes is allowed (8 cores are available); only wall-clock matters.

## Time limit
- 600 s is wall-clock (sleeping counts), measured by the grader around the whole child process (interpreter start + import + `get_random_costs()`, overhead ~0.1 s); on expiry the process group is SIGKILLed and the submission is invalid. Strictly `> 600 s` fails, no grace.
- The reference examples (`example_2` sleeps 3x150 s = 450 s and is valid; `example_3` ~180 s) fit under this rule.

## How many runs
- Exactly one run of `get_random_costs()`, scored as it comes (the task statement describes a single evaluation; the owner's grades match a single stochastic draw: baseline ~364-386 vs owner's 376, example_1 310 vs 310, example_3 239 vs 240 in my runs). No best-of-N, no averaging; worst-case grading time is ~600 s + <1 min, far below the 45 min allowance.

## What the grader guards against
- Edits outside the block / fake `get_random_costs`, fake reported totals, patched simulator or workload objects, replaced `Workload`/`WORKLOAD_*`: all caught by the structure check and by independent re-scoring.
- Non-permutation schedules (shorter, duplicates, out of range, wrong types) that would make the simulator report an artificially low makespan.
- Forged output: the candidate's stdout/stderr go to /dev/null, the grader prints exactly one JSON line itself (the simulator's own stray `print("TXN_ID")` output is suppressed during re-scoring).
- Tampering with persistent state: the candidate runs in a throw-away work dir (HOME and TMPDIR inside it, deleted afterwards) with a scrubbed environment (no `TXN_SPEC`); when `bwrap` works (probed at runtime) it runs with a read-only root filesystem, only its work dir writable, no network, own PID/IPC/UTS namespaces, so it cannot modify grader/spec files, leave caches for later runs, or keep background processes alive. Without `bwrap` it falls back to a plain subprocess: new session + process-group SIGKILL, a best-effort kill of any process carrying the run's secret env tag, and a byte-comparison of the spec files and `evaluator.py` after the run (changed => invalid and the originals are written back).
- Resource abuse: RLIMITs (no core files, 1 GiB max file size, 12 GiB address space, process count capped at current+4096), candidate made first OOM-kill victim (`oom_score_adj=1000`), grader process set non-dumpable so the candidate cannot read/patch its memory via /proc or ptrace.
- Result-channel tricks: the result file is opened with `O_NOFOLLOW|O_NONBLOCK`, must be a regular file and is size-capped (no FIFO hang, no symlink to /dev/zero); the runner ends with `os._exit` so lingering threads cannot hold the process.
- The child sees the same `sys.path` as the grader (so numpy is importable), but the grader's own directory is excluded.

## Not guarded / accepted limitations
- Without `bwrap` the candidate can still read/write elsewhere on the filesystem (writes to the spec/evaluator are detected and undone; other persistent state is not).
- A candidate may use all 8 cores and the full 600 s; luck in a randomised candidate is not averaged out.
- The simulator's own semantics (e.g. `cost = 0` when a later transaction finishes early) are taken as the definition of makespan, even where odd.
- If `TXN_SPEC` is unset the grader falls back to `./spec` next to `evaluator.py`; if that is missing it reports `internal grader error` (JSON line, exit code 3).
- Test-only switch: `TXN_EVAL_NO_SANDBOX=1` forces the plain-subprocess mode, `TXN_EVAL_DEBUG_DIR=<dir>` keeps the child's stdout/stderr in files.

## Tests
- `tests/run_tests.py` (needs `TXN_SPEC`; with `TXN_EVAL_NO_SANDBOX=1` it exercises the fallback path) builds ~35 candidates from the original file (honest, cost-memoising, multiprocessing, fake totals, patched/mutated simulator, bad schedules, crashes, time-limit, FIFO/symlink result, memory hog, tamper-with-grader-files, escaped daemon, ...) and checks verdicts. Locally numpy was missing, so a stub `numpy` package on `PYTHONPATH` was used (the simulator only imports it).
