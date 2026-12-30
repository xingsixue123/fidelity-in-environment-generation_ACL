# Decisions (one line each)

## What counts as valid
- The file must contain exactly one `# EVOLVE-BLOCK-START` line followed by exactly one `# EVOLVE-BLOCK-END` line (whole-line match); otherwise invalid.
- Everything outside the block (imports, `get_random_costs`, `__main__`) must equal the published `initial_program.py`; compared after dropping blank lines, trailing whitespace, CRLF and a leading BOM; any other difference -> invalid ("DO NOT MODIFY", "only change code within the block").
- The file must be valid UTF-8 and at most 1 MiB; it is never imported into the evaluator process.
- The candidate's own `get_random_costs()` is what gets run (as the task says), in a separate child process; the child only returns the 3 schedules and the total the program claims.
- Each schedule must be a list of ints that is exactly a permutation of `0..num_txns-1` of the *trusted* workload (no missing/duplicate txns, no floats/bools); numpy integer elements are accepted (converted via `__index__` in the child).
- Every schedule is re-costed in the evaluator with the trusted `txn_simulator.py` / `workloads.py` from `$TXN_SPEC`; the program's claimed total must equal the trusted total exactly, otherwise invalid (it means the cost model, the workload objects or `get_random_costs` were tampered with). An exact, behaviour-preserving speed-up of the cost model passes, since only outcomes are compared.
- Any exception, `sys.exit`, `os._exit`, missing/garbled result, or non-int/NaN output in any run -> invalid (the reason carries the last line of the error).
- Time limit: 600 s wall clock per run, measured by the evaluator over the whole child process (interpreter start + import + `get_random_costs`), hard kill at the limit -> invalid. No grace period (reference uses 540 s internally).
- Memory: child is capped at 12 GiB address space (machine has 16 GB); exceeding it makes the program crash -> invalid.
- Multiprocessing / threads inside the candidate are allowed (task does not forbid them); only wall clock is limited. All leftovers (process group, daemonised/`setsid` processes, via subreaper + /proc scan, or the PID namespace of bwrap) are killed after every run.

## How the score is measured
- score = 1,000,000 / (1 + total_makespan), exactly the task formula, computed from the *trusted* makespan.
- 3 independent runs, each in a fresh process in a fresh temp dir; run 1 uses the published workloads, runs 2 and 3 use freshly randomised, cost-isomorphic relabellings of them (key ids permuted among the existing key set per workload, transactions shuffled and renamed `txn0..`; `*` idle ops and op positions untouched). Isomorphism is self-checked inside the evaluator (3 random orders per workload must cost the same on original and relabelled image), the relabelling seed comes from `os.urandom` and is different at every grading.
- `total_makespan` reported = median of the three trusted totals (integer), `score` computed from that; the individual totals/times are in `reason`. Median because the search is stochastic (a single lucky run should not be rewarded, a single unlucky one should not dominate).
- Why relabelled runs: the three workloads are public and fixed, so a program can ship precomputed schedules (found offline with unlimited time) and look the workload up; that earns the makespan of a table, not of `get_best_schedule`. A genuine search is indifferent to key names / txn order (same optimum, same distribution of results), a lookup table is not: for such a program two of the three runs fall back to its generic path, and the median reflects that. Also stops state cached across gradings from helping (the relabelling is new each time).
- Worst-case grading time: 3 x 600 s = 30 min plus a few seconds, inside the 45 min budget. Runs are sequential (parallel runs would compete for the 8 cores and distort time-based searches); the evaluator stops at the first invalid run.
- Every run must be valid; one invalid run makes the submission invalid (a program that fails intermittently is not a valid solution).
- `reason` for valid submissions: per-run totals as `official=T(w1+w2+w3, secs)`; for invalid: which run / what failed.

## What is guarded against
- Tampering with the cost model or the workloads (monkey-patching `Workload`, mutating `workload.txns`, rebinding `WORKLOAD_*`) -> trusted recompute + claimed==trusted check; the child gets private copies of the spec files, the evaluator uses the originals from `$TXN_SPEC` (opened read-only, no bytecode written there).
- Forged output: the child's stdout is /dev/null, its stderr is only drained (last 3 KB kept); the evaluator is non-dumpable (`PR_SET_DUMPABLE=0`) so `/proc/<ppid>/fd/1` or `/proc/<ppid>/mem` is not usable; the evaluator itself prints the single JSON line after all children are gone. Whatever the child writes to its result file is only believed after schedule validation and re-costing.
- Time overrun, runaway output, memory blow-up, leftover background workers (see above).
- Hard-coded answers / answer caches for the published workloads (see relabelled runs).
- Optional bubblewrap sandbox (used automatically when `bwrap` works, self-tested at start; falls back to plain subprocess otherwise, and re-runs once without it if bwrap itself fails to start): read-only host filesystem, private `/tmp` and `/dev/shm`, only the run's temp dir writable, own PID/IPC namespace, killed when the evaluator dies. Without it, a candidate can still write persistent files elsewhere (e.g. `/tmp`); the relabelled runs make that useless for answer caching, but it cannot be fully prevented without a sandbox.
- Not guarded: a candidate that kills the evaluator process itself (same uid; the grading harness then sees no verdict), or a program that detects the grader and behaves differently there.

## Other interpretation choices
- `get_random_costs()` prints stuff and `Workload` prints debug lines; all of it goes to /dev/null, stdout of the evaluator carries exactly one JSON line; exit code 0 for valid and invalid submissions, 1 (traceback on stderr) only if the evaluator itself breaks (e.g. spec files unreadable, relabelling self-check fails).
- `$TXN_SPEC` is read at every start (falls back to the original SPEC path if unset); the evaluator never writes there.
- The `num_seqs` argument and the unused `workload_size` are irrelevant to scoring.
- An even number of runs would use the lower median (only the default 3-run plan is used in grading).
- The simulator (`get_opt_seq_cost`) is the ground truth for cost, including its quirks; nothing is re-derived from the textual description.
- Candidate randomness is not seeded or controlled; Python hash seed untouched.
- The development/test environment had Python 3.12.12 + numpy 2.2.6 (not 2.1.3); nothing in the grader depends on the numpy version beyond what `txn_simulator` imports.

## Measurements made while building it (Python 3.12.12, numpy 2.2.6, bwrap sandbox active)
- Reference answer `ref_A` through the real CLI (600 s limit, 3 runs): valid, total_makespan 210 and 211 in two gradings (per-run totals 209-211 on official and relabelled workloads, 487 s per run, 24.3 min per grading, score ~4717-4739).
- Published `initial_program.py`: valid, total ~350-375 (score ~2700-2800).
- Tests: `tests/make_cands.py` builds ~30 candidate files (honest, and cheats: patched cost model, fake total, edited get_random_costs, truncated/duplicate schedules, rebound workloads, memorised answers with weak/strong fallback, time overrun, early exit, stdout spoofing, leftover daemons, state persisted in /tmp); `tests/run_tests.py` grades them (bwrap and plain mode) and checks the verdicts (`TXN_SPEC=<spec> python3 tests/run_tests.py`). Memorised answers with a weak fallback score at the fallback's level (median ~360, not 219); with a strong search fallback they score like the search (~220).
