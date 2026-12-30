# Grader Design Decisions

## Validity & File Structure
- Candidate files must exist, be valid UTF-8 without null bytes, be at most 1 MiB, and parse cleanly as Python.
- Exactly one standalone `# EVOLVE-BLOCK-START` and one standalone `# EVOLVE-BLOCK-END` comment token must appear in order, and the block between them must parse as standalone Python to block cross-boundary syntax tricks.
- Code after `# EVOLVE-BLOCK-END` (`get_random_costs` and `if __name__ == "__main__"`) must match `$TXN_SPEC/initial_program.py` AST-identically so `get_random_costs` cannot be altered while harmless formatting/comments are tolerated.
- Code before `# EVOLVE-BLOCK-START` may contain only an optional leading docstring and non-wildcard import statements (allowing e.g. `from __future__ import annotations` or standard/numpy imports) while preserving unshadowed `Workload`, `WORKLOAD_1`, `WORKLOAD_2`, and `WORKLOAD_3` bindings (`import random` is optional for deterministic solutions).
- Both `get_best_schedule` and `get_random_costs` must be callable after import, and `Workload`, `WORKLOAD_1`, `WORKLOAD_2`, `WORKLOAD_3`, and `get_random_costs` module bindings must remain unmodified before and after execution.
- Every returned schedule must be an exact `list`, `tuple`, `collections.deque`, or 1D `numpy.ndarray` (no custom subclasses) containing a strict permutation of `0..num_txns-1` with exact `int` or `numpy.integer` elements (booleans, floats, strings, negative indices, duplicates, and wrong lengths are rejected).
- `get_best_schedule(workload, num_seqs)` must return a 2-tuple/list `(makespan, schedule)` with a finite non-negative numeric `makespan`; `get_random_costs()` must return `(total_makespan, [s1, s2, s3])` with a finite numeric `total_makespan`.
- Mutating `workload.txns` or `workload.num_txns` in place during `get_best_schedule` invalidates the submission.

## Scoring & Number of Runs
- Scores are always computed exclusively in the trusted parent process using fresh pristine `Workload` instances loaded read-only from `$TXN_SPEC`; candidate-reported makespans are never trusted for scoring.
- In Trial 0, `get_random_costs()` is executed on the original `(WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)` and its returned `total_makespan` must match the parent's pristine reference makespan sum to catch any simulator or workload tampering.
- The reported `total_makespan` is the arithmetic mean of total makespans across multiple mathematically isomorphic copies of `(WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)` created by CSPRNG-seeded random transaction permutations and random key bijections (preserving the original key set and exact cost landscape).
- Scoring on isomorphic copies neutralizes lookup-table hardcoding, transaction-content matching, offline seed-mining, and free rides from the pre-sorted `0..49 / 50..99` input layout of `WORKLOAD_2` and `WORKLOAD_3` while preserving the exact score scale for genuine algorithms.
- Final `score` is computed as `1,000,000 / (1 + total_makespan)` from the mean `total_makespan` (matching `TASK.md` exactly and avoiding Jensen's-inequality reward for high variance).
- Every submission runs at least 2 isomorphic scoring trials (plus Trial 0 on original workloads and 1 generalization trial = 4 trials total), and fast submissions run up to 5 isomorphic trials as long as projected runtime stays under a 32.5-minute soft cap, guaranteeing worst-case completion well within 45 minutes even for 600-second candidates.
- Each trial runs in a fresh subprocess calling `get_best_schedule` exactly 3 times with `num_seqs=10` under a strict 600-second wall-clock limit so legitimate per-run time budgets, module state, and `multiprocessing` (`fork` and `spawn`) behave identically across trials.

## Generalization & Anti-Memorization Guards
- A generalization trial evaluates `get_best_schedule(w, 10)` on 3 freshly generated unseen workloads: a 20-txn dense workload, a 30-txn mixed-length gapped (`*`) workload, and a 96-txn perturbed/permuted/key-bijected variant of `WORKLOAD_1` (4 dropped txns, 3% r/w flips).
- Failure or invalid schedules on any unseen workload invalidates hardcoded `n=100` or static lookup-table solutions.
- Submissions are rejected for memorization if `WORKLOAD_1` (whose original order is random-like) degrades sharply under isomorphic relabeling (`iso_w1_mean > 1.30 * orig_w1` and `min(iso_w1) > 1.20 * orig_w1`) or under minor perturbation (`pert_w1 > 1.32 * iso_w1_mean`, defeating graph-isomorphism lookup tables), without penalizing honest `range(n)` local search on `WORKLOAD_2`/`WORKLOAD_3`.

## Untrusted-Code Isolation & Security Guards
- Every trial executes in an isolated child process (`start_new_session=True`) with a fresh temporary working directory (`cwd`, `HOME`, `TMPDIR`), a separate read-only runner directory holding only a copy of the submitted file, and a minimal sanitized environment; candidate directories are never placed on `sys.path`.
- The 600-second wall-clock timer is measured strictly in the parent via `time.monotonic()` starting immediately before candidate module import (blocking import-time precomputation and `time`/`SIGALRM` tampering), and the entire process group is terminated with `SIGKILL` on timeout or completion.
- Subprocess `stdout` and `stderr` are redirected to `DEVNULL` and structured results return as a bounded (2 MiB) newline-delimited JSON payload over a dedicated pipe FD, preventing stdout JSON spoofing, pipe-buffer deadlocks, and lingering forked-worker EOF hangs.
- Child processes run with `RLIMIT_CORE=0`, `RLIMIT_FSIZE=64 MiB`, and `RLIMIT_AS=12 GiB` (safe for numpy/OpenBLAS and 8-core multiprocessing on a 16 GiB host), and `$TXN_SPEC` is never modified (`-B` and `PYTHONDONTWRITEBYTECODE=1`).
- Isomorphic permutations, key bijections, and unseen workloads are generated in the parent with `secrets`-seeded randomness and only the final JSON strings are passed to the child, so frame/memory inspection cannot recover the mapping.
- Evaluator `stdout` is buffered/redirected internally until exit so reference simulator debug prints can never corrupt the single-line JSON output, and exit code is 0 for both valid and invalid submissions (non-zero only for evaluator errors).
