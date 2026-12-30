# Decisions (one line each)

## What is a valid submission
- The submission is judged by running the *original* `get_random_costs()` unchanged; only the EVOLVE block may differ from the original file.
- Both marker strings must occur exactly once in the file (marker text smuggled into a string/comment inside the block → invalid).
- Code before `# EVOLVE-BLOCK-START` and from `# EVOLVE-BLOCK-END` on must equal the original (CRLF, BOM and trailing blanks are tolerated); any other edit outside the block → invalid, even a harmless one ("only change code within the block" is an explicit rule).
- The program that actually runs is rebuilt as original prefix + candidate block + original suffix, so nothing outside the block can influence it.
- File must be ≤ 2 MiB, UTF-8, no NUL bytes; unreadable/missing file → `valid:false` (exit 0).
- Each of the 3 returned schedules must be a list of integers (python/numpy-style ints, or anything with `__index__`; not bool, not float) forming exactly a permutation of `0..n-1` of that workload; subsets, duplicates, out-of-range, negative or extra ids → invalid.
- `get_random_costs()` must return `(total, [s1, s2, s3])`; any exception, `sys.exit`, crash, missing result, memory-limit hit or >600 s wall-clock for one run → invalid (the whole submission, not just that run).
- The makespan the candidate's own run reports must equal exactly what the grader recomputes from the returned schedules; a mismatch (monkey-patched simulator/`Workload`, mutated `workload.txns`, redefined `WORKLOAD_*`, …) → invalid.
- Cost of a valid permutation is whatever the original simulator says (its quirks are the cost model; they are not "fixed" or second-guessed).
- Hard-coding is judged by behaviour, not by reading code: a program whose result on the public instances is >15 % better than on isomorphic variants (see below) is invalid ("does not generalise").

## How the score is measured
- Score = 1e6 / (1 + total_makespan) as in TASK.md, with `total_makespan` = mean over the public-workload runs of (cost1+cost2+cost3); the score is computed from that mean (not a mean of scores).
- The reported `total_makespan` can therefore be fractional (mean of n integers); both numbers are rounded to 6 decimals.
- The simulator is run in the *grader* process on an in-memory copy of the original source; the child's schedules are the only thing taken from it, and they are serialised once and scored from that serialisation.
- The program is stochastic (`random`), so one run is a noisy sample (baseline sd ≈ 3 %): it is run several times and the mean is used (a lucky single run, or a lottery over seeds, cannot buy score; mean is the unbiased "what it really earns").
- Runs: 3 public + 1 variant are always executed; further runs (up to 8 public + 3 variant, order O,V,O,V,O,O,O) are added only while a run that hits the 600 s limit would still end before the 40-minute mark, so fast programs get less noisy scores and the worst case (4 × 600 s) fits in the 45-minute limit.
- Runs are sequential (never parallel) so that a candidate using all 8 cores or a wall-clock search budget is not penalised by my own contention.
- The 600 s limit is wall-clock for the whole child process (interpreter start, import of the block, `get_random_costs()`), enforced externally with SIGKILL of the whole process group.
- Reported makespan/score are taken only from public-workload runs; variant runs only decide validity.

## Generalisation (anti-memorisation) check
- Variant runs use the same three workloads with keys renamed by a random permutation of the keys they use and transactions shuffled/renumbered; costs are provably identical for corresponding schedules (tested), so the optimum and a general algorithm's quality are unchanged.
- The variant files are placed where `workloads.py` normally is, so the candidate's `get_random_costs()` runs completely unmodified; a program can only tell the kind of run by comparing the workload content itself.
- Invalid if mean variant total > 1.15 × mean public total (baseline run-to-run sd ≈ 3 %, deterministic heuristics moved ≤ 5 % under variants, tested memorisers (optimum for public instances + baseline or local-search fallback) were 25–37 % worse on variants, so 15 % rejects memorisers/seed lotteries/cross-evaluation caches without false alarms for honest solvers); only the "variant worse" direction is checked.
- Residual: a program that is memorised/cached *and* has a decent general fallback can still gain up to ~15 % (the check bounds the gain, it cannot remove it).
- Variants are seeded from the SHA-256 of the submitted file (+ fixed salt + run index): same file → same variants (reproducible), different file → different variants.

## Sandboxing / what is guarded against
- Candidate code runs in a child Python process in a fresh scratch directory (cwd and TMPDIR), started in its own session, with copies of the *original* `txn_simulator.py` / `workloads.py` written fresh for every run (a run cannot leave tampered modules for the next one) and with `TXN_SPEC` removed from its environment.
- Child limits: core dumps off, address space 12 GiB (a memory bomb ends as `MemoryError` instead of OOM-killing the grader), set by the trusted runner before the candidate is imported.
- Child stdout/stderr are drained and truncated (print floods cannot block or exhaust memory); results travel over a dedicated pipe, not stdout; forged/oversized/garbled messages can only make the run invalid because everything is re-validated.
- After every run the whole process group is SIGKILLed and the grader (a child-subreaper) also kills any re-parented/daemonised descendants, so nothing computes in the background or survives into the next run.
- Scratch directories are removed even if the candidate chmod-ed them.
- TXN_SPEC is only read (never written); the grader keeps its own in-memory copy of the spec files.
- numpy is imported by the simulator but never used; if numpy is missing (dev boxes) a stub module is used so the grader still runs — on the grading machine the real numpy 2.1.3 is used.
- Not prevented (no root/namespaces assumed): a candidate can still write to shared locations such as /tmp (blocking file writes would break `multiprocessing`), kill its parent, or fork-bomb; the generalisation check is the defence against cross-evaluation caching, nothing else is attempted.

## Output / exit codes
- Exactly one JSON line `{"valid","total_makespan","score","reason"}` on stdout; invalid → `null`/`null` plus a short reason; exit 0 for both outcomes.
- Non-zero exit (message on stderr, no JSON) only if the grader itself cannot work: wrong CLI usage, `TXN_SPEC` unset or unreadable, or an internal bug.
- The first invalid run ends the evaluation immediately (no point running the rest).
