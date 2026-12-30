# Grader decisions — Transaction Scheduling: Minimize Makespan

One line per interpretation choice. "Published" = the three workloads in `workloads.py`; "relabelled" = an isomorphic copy (see Scoring).

## What is graded
- The submission is the whole edited `initial_program.py`; the grader runs it exactly as published: module import, then `get_random_costs()`, which calls `get_best_schedule(Workload(WORKLOAD_i), 10)` for i = 1, 2, 3.
- The `if __name__ == "__main__":` block is not executed (the module is imported as `initial_program`), matching "the evaluation runs get_random_costs()".
- The makespan `get_best_schedule` returns is ignored, as in `get_random_costs`; only the returned schedules matter.

## Static validity (checked before running anything)
- The file must be UTF-8 (a BOM is allowed), at most 2 MiB, contain no NUL bytes, and compile under Python 3.12.
- It must contain exactly one `# EVOLVE-BLOCK-START` line and, after it, exactly one `# EVOLVE-BLOCK-END` line (compared after stripping the line).
- "Only change code within the EVOLVE block" is enforced. Text before START and after END must equal the published file line by line, ignoring line endings (CRLF/LF), trailing whitespace and blank lines. Comment lines outside the block count as code.
- The top-level statements outside the block must also have the same AST as the published file, and no statement (including decorators) may cross a marker line. This catches tricks that leave the text intact but change meaning, such as a decorator at the end of the block applied to `get_random_costs`.
- The block may contain anything: imports, helpers, module-level code, rebinding of globals. Everything it could tamper with is made irrelevant by the checks below rather than banned.

## Run validity (every run must pass; one failure makes the submission invalid, with no retries or partial credit)
- Time limit: 600 s of wall-clock per run, measured by the grader's own clock. It covers importing the submission (module-level code in the block counts) plus `get_random_costs()`. It excludes interpreter start-up and the pre-import of numpy, the simulator and the workloads (done before the clock starts).
- A run that exceeds 600 s, raises (including `SystemExit` and `MemoryError`), dies or exits without a result is invalid.
- Each of the three returned schedules must be a sequence of exactly `num_txns` (100) integers that is a permutation of `0..num_txns-1`. The simulator does not check this itself: `[0]` or `[0]*100` would otherwise score 16 or 115.
- Accepted element types: Python `int` and numpy integers (converted with `operator.index`). Bools and floats are rejected. Lists, tuples, numpy arrays and other sequences are accepted (anything that supports `len()` and indexing, like the simulator).
- Negative indices are rejected (Python would silently accept `txns[-1]`).
- The total that `get_random_costs()` reports must equal the grader's own recomputation for the returned schedules (tolerance 1e-6). A mismatch means the cost model or the workload objects were tampered with (e.g. a monkey-patched `get_opt_seq_cost`, mutated `workload.txns`, reassigned `WORKLOAD_i`), so the run is invalid.

## Scoring
- Makespans are never taken from the submission. For each workload the grader recomputes `Workload(json).get_opt_seq_cost(schedule)` in its own process, using the pristine `txn_simulator.py` and workloads read from `TXN_SPEC` before any submission code runs.
- A run's total makespan is the sum of the three workload makespans, as in `get_random_costs()`.
- Runs alternate: a published run, then a relabelled run, as one pair. The grader does at least 1 pair and at most 10.
- A new pair starts only if a worst-case pair (2 × (600 + 30 + 10) s) still fits in a 2550 s run budget. Fast programs get 10 pairs; programs that use the full 600 s get 2 pairs. The worst-case total stays under the 45-minute cap.
- Relabelled copy: a fresh random permutation of the transaction order plus a random bijection of key ids within the workload's own key set. Op order inside each transaction, `*` placeholders, op types and the JSON/`workloads.py` layout are preserved.
- Under that relabelling every schedule's makespan is exactly preserved (the simulator uses only key equality and sequence position). The grader checks this on random schedules at start-up and refuses to grade if it ever fails.
- Each relabelling is generated right before its run with `random.SystemRandom`. Only the relabelled JSON is kept; the mapping is never stored or shown to the child.
- `total_makespan = max(mean over published runs, mean over relabelled runs)`, i.e. the worse of the two.
- `score = 1_000_000 / (1 + total_makespan)`, as in TASK.md. The score is computed from the mean makespan (not the mean of per-run scores) so that the score/makespan formula holds exactly for the reported pair.
- Why relabelled runs exist: the published workloads are fixed and public. Without them, a program could earn more than its algorithm does by:
  - hardcoding or memorising schedules, or looking them up by content;
  - caching results in files across evaluations;
  - choosing a random seed tuned on the published instance;
  - exploiting the published transaction order: `list(range(100))` scores 537 on the published workloads but about 660 on relabelled copies, and that index order beats the initial program on workloads 2 and 3.
- Why "the worse of the two": the score is never better than what the stated protocol (published workloads) gives, and never better than what the program achieves on an unseen labelling of the same problem. Detecting relabelled runs gains nothing.
- Known cost of "the worse of the two": for honest randomised programs it adds a small pessimistic bias (about 0.56·σ/√k, where σ is the per-run std and k the runs per side; about 3 makespan units for the initial program at k = 10).
- Programs whose quality depends on labels (index-order tie-breaking, numeric key values used as hotness hints) are scored on their label-independent performance. This is intended.
- Reported `total_makespan` is printed as an integer when integral, otherwise as a float rounded to 6 decimals. `score` is a float. Both are `null` when invalid.

## Execution environment and isolation (the submission is untrusted)
- Each run uses a fresh `python3 -I` child process: a new session, cwd set to a fresh private temp dir, and a minimal environment (`PATH`, private `HOME`/`TMPDIR`, `C.UTF-8` locale, no `TXN_SPEC`).
- That temp dir holds a copy of the submission, the pristine `txn_simulator.py` and either the pristine `workloads.py` or a relabelled one with the same layout.
- Runs are sequential, and each run gets the whole machine (8 cores, no CPU pinning). multiprocessing and concurrent.futures (fork and spawn) work and are allowed.
- Per child process: address space limited to 12 GiB above the harness baseline after its pre-imports (beyond that the program gets `MemoryError`, so the run is invalid), core dumps off, and `RLIMIT_NPROC` set to the current task count + 4096 to blunt fork bombs.
- Results travel over a dedicated pipe as one JSON line after a `READY` handshake, capped at 1 MiB. The grader trusts nothing in it except the three integer lists, which it re-validates and re-scores. A forged message can at most hand in a schedule the program could have returned anyway.
- Any malformed result is an invalid submission (exit 0), never a grader failure. This covers deeply nested JSON (`RecursionError`), non-UTF-8 bytes and wrong shapes. A huge reported integer total is compared exactly as an int and never converted to float, so it cannot raise `OverflowError`.
- The child's stdout goes to `/dev/null` and stderr is drained by the grader (only a short tail is kept, for error messages). The submission can never write to the grader's stdout through inherited descriptors.
- The grader marks itself non-dumpable (`PR_SET_DUMPABLE=0`). A same-uid child therefore cannot open `/proc/<grader>/fd/1` to inject a fake JSON line (tested: this works without the flag) or read the grader's memory.
- The grader is a child subreaper (`PR_SET_CHILD_SUBREAPER`). After every run it SIGKILLs the child's process group and every re-parented descendant, including double-forked `setsid` daemons, within a bounded 8 s cleanup. Then it deletes the temp dir without following symlinks.
- SIGTERM to the grader kills the current run and prints `valid: false`, `reason: evaluator interrupted`, with exit code 1.
- The parent never imports or executes submission code. Its only work on the submission is `ast.parse`/`compile` plus validation and recomputation of plain JSON data.
- The grader never writes into `TXN_SPEC`: spec files are read as text and executed from memory, so no `__pycache__` is created.

## Output and exit codes
- stdout always carries exactly one JSON line: `valid`, `total_makespan`, `score`, `reason`. `reason` is at most 600 characters and explains the first failure, or summarises the published and relabelled means when valid. Per-run details go to stderr.
- Exit 0 for valid and invalid submissions, including an unreadable or missing submission path. Exit 1 when the grader itself breaks: `TXN_SPEC` missing or unreadable, harness start-up failure, failed relabelling self-test, or interrupted. Exit 2 for wrong usage. A JSON line is printed in every case.
- `TXN_EVAL_TIME_LIMIT`, `TXN_EVAL_READY_TIMEOUT`, `TXN_EVAL_BUDGET`, `TXN_EVAL_MAX_PAIRS` and `TXN_EVAL_CHILD_SYSPATH` are test-only overrides. They come from the grader's environment, which submissions cannot influence. Production uses the defaults above.

## Known residual risks (outside what a single-file grader can enforce; should be handled by the grading infrastructure)
- The submission runs with the grader's uid. It can kill or stop the grader, and that only produces a missing or invalid result, never a better score.
- It can also write to `/proc/<pid>/fd` of dumpable ancestor processes, such as a wrapping shell holding the same stdout pipe. Red-team confirmed: a submission wrote a fake passing verdict to the grandparent's fd 1 and then SIGKILLed the grader.
- The grader's own stdout stays clean: it is empty and the exit code is 137. So infrastructure must read the grader process's own stdout pipe, not a shared ancestor stream, treat a non-zero exit or missing line as failure, and preferably run the grader in a fresh container or as a separate uid.
- Files the submission writes outside its temp dir (e.g. `/tmp`, or `site-packages` if writable) persist. Within one grading they cannot raise the score: caches cannot match fresh relabellings, and scoring uses data recomputed in memory. Across submissions, the grader's files and Python installation should be read-only or freshly provisioned.
- A program that solves the workload-isomorphism problem (maps a relabelled copy back to the published one) could reuse precomputed schedules. That takes a dedicated matcher for transactions and keys, and it is not defended against beyond making it necessary.

## Tests
- `TXN_SPEC=/path/to/spec python3 tests/run_tests.py` generates 37 submissions (`tests/make_candidates.py`, written to `tests/candidates/`) and checks each verdict.
- Valid cases: baseline, CRLF baseline, local search, tuple and list-subclass returns, multiprocessing fork and spawn, 40 MB output flood.
- Invalid cases: partial, duplicate and negative schedules; monkey-patched cost; mutated txns; swapped global workloads; timeouts at import and at run time; `os._exit`, `sys.exit`, exceptions, a 20 GiB allocation, forged result messages (a fake schedule, deeply nested JSON), a reported total of `10**400`; and every static violation.
- Penalised but valid: hardcoded identity order and lookup-by-content.
- Also tested: stdout injection blocked, daemon killed, and the adaptive run budget.
- On a machine without numpy the tests use `tests/stub_numpy` automatically (the simulator imports numpy but never uses it).
