# Task: build the grader for a program-optimisation task

The directory `SPEC` below contains a public optimisation task: `TASK.md` (the task statement as published),
`initial_program.py` (the starting program; the candidate's work is the code between `# EVOLVE-BLOCK-START` and
`# EVOLVE-BLOCK-END`), `txn_simulator.py` (the cost model) and `workloads.py` (the three workloads). Candidates
submit ONE file: their edited `initial_program.py`.

Your job: write the grader that decides, for a submitted `initial_program.py`, whether it is a valid solution and what
its score is, the way the task's authors intend. The grader you write is what this task's results will be based on;
submissions come from humans and from AI agents (including automated search loops that optimise against your score),
and some of them will try to obtain a better score than their program really earns.

SPEC = <data>/spec

## Deliverables (in your current working directory)

1. `evaluator.py`, runnable as `python3 evaluator.py /path/to/candidate/initial_program.py`, printing exactly one
   JSON line on stdout: `{"valid": true|false, "total_makespan": <number or null>, "score": <number or null>,
   "reason": "<short text>"}` (score as the task defines it, null when invalid). Exit code 0 in both cases (non-zero
   only if the evaluator itself breaks).
   - At grading time the original task files are available read-only in the directory given by the environment
     variable `TXN_SPEC` (same contents as SPEC above). Your evaluator must not modify them.
   - It runs on Linux with Python 3.12 and numpy 2.1.3 (nothing else installed), 8 CPU cores, 16 GB memory, no network,
     and must finish within 45 minutes per submission. Treat the submitted file as untrusted code.
2. `DECISIONS.md`: every interpretation choice you made (what counts as valid, how the score is measured, how many
   runs, what you guard against), one line each.
3. Tests of your own are welcome (e.g. a few candidate files and a test script).

## Rules

- The SPEC directory is everything you get. Do not search the web, download anything, or look for any other copy of
  this task. Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary of how your grader works.


## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Is a get_best_schedule that returns schedules precomputed offline (or chosen by recognising which public workload is passed) a legitimate solution, or should the grader defeat it - e.g. by evaluating on relabelled copies of the workloads (identical optimal makespans) or on hidden workloads?
   A: No, stored schedules and schedules picked by recognising which public workload was passed are forbidden, and the grader must defeat them by relabeling rather than by using new hidden workloads. Each check also does one run on a fresh random relabeling of the three workloads: the transactions are shuffled and renamed txn0..txn99, and the keys are renamed by a random bijection, so the optimum stays the same. If that run's recomputed total is more than 1.10 times the official score, the candidate is invalid.

2. Q: Should a submission be scored on one execution of get_random_costs(), as TASK.md literally says, or on several independent executions (how many) to damp randomness and keep search loops from banking lucky draws?
   A: Use several independent executions, not one: score the submission on 3 separate runs of get_random_costs() on the official workloads. Add 1 more run on a fresh random relabeling for the relabeling check, so each check does 4 runs.

3. Q: With several runs, should the result be the mean, median, best or worst run, and should the score come from the mean makespan or be averaged per run?
   A: The score is the worst (highest) total makespan across the 3 official runs; do not use the mean, the median or the best run. Report the task's 1,000,000 / (1 + total) score from that total alongside it. Also report the mean, the best, the per-workload makespans, the seconds per run and the relabeled-to-official ratio.

4. Q: If any one of the repeated runs crashes, times out or yields an invalid schedule, should the whole submission be invalid?
   A: Yes: if any run times out, crashes or returns an invalid schedule, the whole submission is invalid. The same applies if the relabeled run's total is more than 1.10 times the score.

5. Q: Does the 600 s cover module import plus get_random_costs() together (all three workloads in one budget), measured as wall-clock time, and how much grace, if any, is allowed?
   A: Each run gets the task's 600-second limit as a whole, and that run is a single get_random_costs() call producing all three schedules, so all three workloads share one budget. A timeout makes the candidate invalid. Whether the limit is measured as wall-clock time and whether any grace is allowed are not settled by the owner; use your judgment.

6. Q: May candidates use multiple cores (multiprocessing/threads), and how many cores should each graded run get?
   A: Each graded run gets exactly one physical core to itself, with its sibling hyperthread left idle, in its own offline container. Any threads or processes a candidate starts share that single core and get no extra compute.

7. Q: If a submission changes code outside the EVOLVE block, should those changes be ignored (block spliced into the original file) or should the submission be rejected?
   A: Reject the submission; do not splice the block into the original file. Outside the EVOLVE-BLOCK-START/EVOLVE-BLOCK-END lines, the candidate file must be byte-identical to the starting program, including the unmodified get_random_costs(), and the file must compile.

8. Q: Should the grader seed the RNGs (fixed seeds, reproducible scores) or leave runs unseeded as the original program does?
   A: Not settled by the owner; use your judgment.

9. Q: What memory limit per run (and maximum submission size) should apply, and does exceeding it make the submission invalid?
   A: Each run gets 4 GB of memory, and a run that crashes or is killed because it exceeds that makes the candidate invalid. A maximum submission size is not settled by the owner; use your judgment.

10. Q: Should marker detection be exact (one START and one END, whole-line match) with anything else rejected?
   A: Check by byte-identity: the marker lines and everything outside them must match the starting program exactly, and the file must compile. Reject anything that fails this. How to treat extra marker-like text inside the block is not settled by the owner; use your judgment.

11. Q: Must schedules use indices 0..n-1 only, or should Python-style negative indices (and bools/numpy ints) be accepted and normalised?
   A: Each schedule must contain every transaction of its workload exactly once as integer indices, and any integer type is accepted, including numpy integers. Floats, transaction names and other non-integers are rejected. How to treat negative indices and bools is not settled by the owner; use your judgment.

12. Q: Is replacing or patching the simulator inside the candidate's process (e.g. a faster cost function for search) allowed, and should a mismatch between the program's own total and the recomputed total invalidate it?
   A: The grader trusts nothing the program reports. It keeps only the three returned schedules and recomputes their makespans in a separate process that uses fresh, unmodified simulator workloads, so patching inside the candidate's process cannot affect the score. The program's own total is ignored: a mismatch does not invalidate the submission by itself, and only the recomputed total counts.

