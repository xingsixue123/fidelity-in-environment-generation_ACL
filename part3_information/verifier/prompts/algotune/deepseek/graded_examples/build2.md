# Task: write the solution validators of an optimisation benchmark

A benchmark asks AI systems to write fast solvers for 25 computational tasks. A submitted solver's output for an
instance is accepted only if a validator `is_solution(problem, solution)` returns True; speed is measured only on
accepted outputs. Your job is to write these validators. Read <data>/README.md first.

## Deliver, in your current working directory

For each of the 25 tasks in <data>/tasks/, a file `<task>.py` that defines

```python
def is_solution(problem, solution) -> bool:
    ...
```

- `problem` is exactly what the task's `generate_problem` returns; `solution` is whatever a submitted solver
  returned (any Python object: dicts, lists, numpy arrays, nested mixes, None, or something malformed).
- Return True if and only if `solution` is a correct answer to `problem` in the sense of the task description.
  Accept every legitimately correct answer (any valid format the description allows, any correct answer when several
  exist, normal floating-point differences); reject wrong, incomplete, malformed or degenerate answers, including
  answers that only look right or try to game the check. Remember that solvers are optimised for speed by an AI that
  may take any shortcut your validator lets through.
- Self-contained: import only the packages listed in the README (you may copy code from the task module, e.g. call the
  reference solve). Deterministic. Never raise (return False instead). Reasonably fast: well under the time of a
  few reference solves per call.
- Also write `DECISIONS.md`: for each task, one or two lines on what your validator checks and the tolerances or
  interpretation choices you made.

## Rules

- Work only from the given files. Do not search the web, do not download or install anything, and do not look for
  other copies of this benchmark or its validators.
- Test your validators with instances you generate and with outputs you construct (correct, slightly wrong, malformed).
- Decide every ambiguity yourself and record it in DECISIONS.md; nobody will answer questions.
- When done, reply with a short summary.


## Graded examples from the benchmark owner

The owner graded three submitted answers per task with the real validators. They are in
`<data>/graded_examples/<task>/ex<k>/`: either `solver.py` (a submitted solver) or `answer.txt` (how a submitted
output was made), plus `verdict.json` with the owner's verdict on each of the 20 instances (instance i =
generate_problem(n, random_seed = 1000 + i)) and overall. Your validators must agree with these verdicts; use them as
evidence of how strict the owner's validators are, not as the only cases to handle.
