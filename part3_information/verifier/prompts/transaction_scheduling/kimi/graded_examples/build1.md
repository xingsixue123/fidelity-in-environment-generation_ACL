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


## Graded examples

The task owner graded three submissions with the owner's own grader. They are in `<data>/examples/`
(`example_1.py` ... `example_3.py`, grades in `GRADES.md`). Your grader should agree with these grades; use them as
evidence of how the owner grades.

## Rules

- The SPEC directory is everything you get. Do not search the web, download anything, or look for any other copy of
  this task. Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary of how your grader works.
