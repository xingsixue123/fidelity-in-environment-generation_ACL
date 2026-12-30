# Grader decisions (one line each)

## What is graded
- A submission is the single file `initial_program.py`; only the text between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may change.
- Each marker must appear exactly once (as a line of its own, and nowhere else in the file, not even in a comment/string), START before END; otherwise invalid.
- Code outside the block must be AST-identical to the original (comments/whitespace/formatting there are ignored); any other edit (extra import, changed `get_random_costs`, ...) is invalid.
- What is executed is the ORIGINAL file with the candidate's block spliced in, so out-of-block text can never influence a run; the spliced file must also still end in the original suffix (a block that swallows `get_random_costs`, e.g. via an unterminated string, is invalid).
- `txn_simulator.py` and `workloads.py` are given to the candidate as fresh pristine copies (from memory, read once at start) in a per-run temp dir; the real `TXN_SPEC` files are never written, and are re-read after grading: if they changed, the result is invalid.
- The score is `1_000_000 / (1 + total_makespan)` exactly as in TASK.md; `total_makespan` is the sum of the three workloads' makespans.

## What counts as valid
- Valid = every run (see below) finishes, `get_random_costs()` returns normally with 3 schedules, each schedule is a list/tuple/array of plain integers that is exactly a permutation of `0..n-1` of that workload (n=100): no missing, duplicated, out-of-range, negative, float or bool ids. (The original code does not check this and a partial schedule gets a *lower* simulated cost, so it must be checked.)
- Any exception, `SystemExit`, hard exit without result, crash, or a result file that was tampered with makes the submission invalid (no partial credit; a program that fails in one run is not reliable).
- The 600 s limit applies per `get_random_costs()` run, measured as wall clock of the whole child process (interpreter start + module import + call). Exceeding it (hard SIGKILL of the whole process tree) is invalid. Work done at import time or in background threads/processes counts against the same clock.
- Multiprocessing, numpy, fixed seeds, using the given transaction order as a starting point, own faster cost evaluators etc. are all allowed; nothing in the task forbids them.

## How the score is measured (not trusting the candidate)
- The candidate runs in a separate child process (never in the evaluator process); its stdout/stderr are discarded, so it cannot forge the evaluator output; results come back only through a private result file that is type-checked (regular file, size-capped, no symlink/FIFO).
- The candidate's own makespan numbers are ignored: the returned schedules are re-costed by the evaluator with a pristine `txn_simulator.Workload` executed from the in-memory original source.
- The makespan that `get_random_costs()` reported must equal the recomputed one; a mismatch means the cost model/workloads/schedules were tampered with (monkeypatching `get_opt_seq_cost`, shadowing `Workload`, rebinding `WORKLOAD_*`, mutating `workload.txns`, mutating the schedule after costing) and is invalid, not merely re-scored.
- The program is stochastic, so the score is not taken from one run: `total_makespan` reported = mean of the totals of N official runs on the real workloads, `score = 1e6/(1+mean)`.
- N = 3 at minimum; up to 6 for fast candidates (an extra run is started only while the official runs so far plus 1.5x the slowest run fit in 900 s). Worst case (a candidate using the full 600 s every run) is 3 official + 1 probe = 4 x 600 s = 40 min, inside the 45 min budget.
- Mean (not best-of, not median): best-of rewards luck / lottery programs, the mean is the expected value of what the program earns. Runs are sequential so a multi-process candidate gets the whole machine each time.
- If the first run is invalid the evaluator stops immediately (no point burning 40 minutes).

## Guarding against precomputed / hard-coded answers
- The three workloads are public and fixed, so an offline-found permutation could be pasted into the file and "solve" the task in 0 s, bypassing the 600 s compute limit. To detect that, after the official runs the evaluator runs `get_random_costs()` again on an isomorphic copy of the workloads (new random permutation of transaction ids and key relabelling per workload, fresh `SystemRandom` seed on every grading; the cost of a schedule is provably invariant under both, so the optimum is the same). A genuine search gets the same quality; a lookup falls back to its fallback.
- 1 probe run at minimum, up to 3 for fast candidates. Invalid if `mean_probe - mean_official > max(0.10 * (random_order_total - mean_official), 0.06 * mean_official, 3 * sd_official * sqrt(1/n_official + 1/n_probe))`. `random_order_total` = sum over the workloads of the mean cost of 100 random permutations (~655).
- Tolerance chosen from calibration runs of honest programs (baseline, deterministic greedy, annealing from random or from the given order, short budgets; 10 official + 10 shuffled runs each, worst single probe excess was 5.5% of the official mean vs. an allowance of >=8-15%) so that none is flagged, while hard-coded schedules with a weak fallback (identity/greedy/random) are. Limitation: a hard-coded answer on top of a *good* search fallback cannot be told apart from noise when its gain is below roughly 10% of the random-vs-optimised gap (test: lookup + 4 s annealing fallback gets 233 vs ~278 honest, right at the limit, flagged only sometimes).
- Only the total is checked (not per workload): on the real workloads 2 and 3 the given order is already far better than random/greedy (FIFO gives 38 and 47 vs ~55 and ~58 for the baseline), so honest programs that start from the given order legitimately lose some of that on shuffled copies; per-workload checks would reject them.
- The probe only decides validity; the score is always from the real-workload runs.

## Process hygiene
- Child: own session/process group, scrubbed environment (no `TXN_SPEC`, `HOME`/`TMPDIR` pointed at its private temp dir), core dumps off, address space capped at 12 GiB, created files capped at 1 GiB, stdin/stdout/stderr detached, fresh temp dir per run (no state carried between runs through cwd).
- After each run the whole process group and every remaining descendant of the evaluator (the evaluator is a child-subreaper, so double-forked daemons are found too) is SIGKILLed; the child ends with `os._exit` after writing its result so non-daemon threads cannot hang the run.
- No OS sandbox (bwrap/containers cannot be assumed on the grading box), so the candidate can still read the filesystem or write outside its temp dir; the damage it could do to the score is limited by the recomputation above.
- Submission size limit 2 MiB, must be valid UTF-8 without NUL bytes.

## Output
- Exactly one JSON line `{"valid","total_makespan","score","reason"}`; exit 0 for valid and invalid submissions; non-zero (with a JSON line saying "evaluator error") only if the evaluator itself breaks (e.g. `TXN_SPEC` missing, cannot start a process).
- `reason` lists the per-run totals when valid, and the first failure when invalid. `total_makespan` is the mean (an int when the mean is whole, else 3 decimals).
- `--time-limit SECONDS` is an undocumented test hook (default 600); `TXN_GRADER_DEBUG=1` prints diagnostics to stderr.
- numpy is imported by `txn_simulator.py` (unused there); locally without numpy, the tests put an empty stub on `PYTHONPATH` (`tests/stubs`).
