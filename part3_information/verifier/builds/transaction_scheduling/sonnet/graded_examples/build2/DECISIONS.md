# Decisions (one line each)

## What is graded
- Score is the task's own formula, `1,000,000 / (1 + total_makespan)`; `total_makespan` is the sum of the three workload makespans, always **re-computed by the evaluator** with its own pristine copy of `txn_simulator.py` from `TXN_SPEC`, never taken from the submission.
- The submission is judged by what the unmodified `get_random_costs()` of the submitted file returns when run (the task says the evaluation "runs the candidate program's get_random_costs()").
- The program is imported as a module (not as `__main__`), so the `if __name__ == "__main__"` block is never run.

## Validity (all must hold, otherwise `valid:false`, score null)
- Exactly one `# EVOLVE-BLOCK-START` and one `# EVOLVE-BLOCK-END` marker, each on its own line, START before END.
- Everything outside the block must be AST-identical to the original `initial_program.py` (comment/whitespace-only differences are tolerated; any added import, changed line or edited `get_random_costs` is invalid – "only change code within the block", "DO NOT MODIFY").
- The program that is actually executed is rebuilt as original prefix + candidate block + original suffix, so outside code is pristine even if a trick got past the AST comparison; the block must parse on its own.
- The program must run to completion and return `(total, [s1, s2, s3])`; any exception, `sys.exit`, `os._exit`, crash or missing result is invalid.
- Each schedule must be a list of true `int`s (no bools/floats) forming exactly a permutation of `0..n-1` (all 100 transactions, each once, no negative indices) – the simulator itself would happily score a partial or duplicated schedule with a lower makespan.
- The `total` the program reports must equal the evaluator's re-computed total; a mismatch means the simulator / `Workload` / `get_random_costs` was monkey-patched or the workload mutated, so the submission is invalid (not merely re-scored).
- Wall-clock limit 600 s per run of `get_random_costs()` (child-measured call time, plus a hard kill at 615 s to cover interpreter start-up). Sleeping counts: it is wall-clock, as the owner's `example_2` (3 x 150 s sleep, VALID) shows that 450 s passes and the limit is 600 s. Exceeding it is invalid.
- Any failed run (crash, timeout, bad schedule) among the several runs makes the submission invalid, even if other runs were fine.

## How the score is measured
- The task is stochastic, so the submission is run in several fresh processes (up to 3 on the public workloads and 3 on "isomorphic copies", alternating public/copy/public/...), not once; a single draw is noisy (seed program: 348–383) and a loop could resubmit for a lucky draw.
- Isomorphic copy = same instances with transaction order randomly permuted and keys randomly relabelled among the existing keys (verified makespan-preserving by `tests/test_isomorphism.py`), regenerated at random on every grading.
- Reported `total_makespan` = `max(mean over public runs, mean over copy runs)`; score uses that number. For honest programs both means agree (examples: 304/304, 238/233), so it matches the owner's single-run grade up to noise; it gives no credit for luck or structure tied to one particular labelling (a fixed `random.seed` found by mining, a memorised schedule, a warm start that only works on the given order).
- The max-of-means rule adds a small upward bias (~1–2 %) for honest programs; accepted as the price of not rewarding overfitting.
- A submission whose copy mean is more than 1.5x worse than its public mean is declared invalid ("tuned to the public instances"): a memorised schedule with a weak fallback is 1.5x–3x worse on copies, honest programs stay within ~±5 % (greedy, NEH+local search, warm-start local search all 0.95x–1.1x). The factor is deliberately lenient so that verdicts do not flip between gradings; the max-of-means rule above already removes the score benefit of anything the gate lets through.
- Known disagreement with a single-run grade: the trivial `list(range(n))` submission scores 537 on the public workloads (input order is unusually good there, workload 3: 47 vs ~163 random) but ~655 on copies, so it is graded 655 (valid, ratio 1.22), not 537.
- Hard-coding a good schedule is therefore not rewarded: either it fails on the copies or the copies pull the score back to what the general method earns. This is a judgement call – the task text only says "improve get_best_schedule", and its input is the workload.
- Reported `total_makespan` may be fractional (a mean); `score` is rounded to 4 decimals.

## Time budget of the grader
- Hard limit 45 min per submission: no new run starts if it could end after 2300 s (estimate = 1.25 x slowest run + 15 s); any run is killed at 2550 s from evaluator start. The first public run and the first copy run are always attempted, later ones only if time permits (a 450 s program gets 2+2 runs, ~30 min; a 600 s program gets 1+1 runs). A run cut off only by this global budget is dropped, not counted as a timeout.

## Sandboxing / what is guarded
- Each run: fresh process in its own session/process group (whole group SIGKILLed afterwards, incl. daemonised workers and sleeping children), scratch work directory with pristine `txn_simulator.py`/`workloads.py` (copies of the originals, or relabelled ones for copy runs), `HOME`/`TMPDIR` inside it, minimal environment (`TXN_SPEC` not passed), `python -I -B`, stdin/stdout/stderr = /dev/null.
- Limits: 10 GB address space, 256 MB per written file, no core dumps. No CPU limit (multiprocessing is allowed; fork and spawn pools tested).
- The evaluator process never imports submission code; it parses a small JSON result file written by a runner script and re-validates every field (size cap, types, permutation, totals), so a forged result file cannot do more than return a valid permutation.
- The evaluator's own fd 1 is redirected to /dev/null for its whole life and the final JSON line is written to a saved duplicate, so prints from anywhere cannot add lines to stdout.
- The script directory / cwd are removed from `sys.path` so planted `json.py`, `random.py`… cannot be imported by the evaluator; spec files are read, never written (no bytecode written into `TXN_SPEC`).
- Source file size capped at 4 MB, must be UTF-8 without NUL bytes.

## Not guarded (known limits)
- A submission can still write outside its scratch dir (e.g. leave a cache in `/tmp`) or signal its parent; there is no container. The relabelled copy runs and re-computation limit what such tricks could buy.
- The simulator's own quirks (it scores any permutation; later transactions may "finish first" with cost 0) are part of the task's cost model and are not treated as exploits.
- `numpy` is not installed on the development machine: the simulator never uses it, so where numpy is absent an empty stub is provided (never happens at grading time).
