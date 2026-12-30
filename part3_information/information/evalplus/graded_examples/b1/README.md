# Function-level coding tasks: build the hidden grader

Each file in `tasks/` is the complete problem statement a programmer receives: a Python function signature with a
docstring (and sometimes doctest-style examples). A programmer answers a task by submitting a Python program that
defines that function (helper functions, imports and extra code are allowed).

Task ids in this batch: P000, P002, P006, P009, P022, P023, P032, P039, P052, P063, P076, P099, P102, P112, P123, P124, P126, P127, P128, P135

## What you must deliver

`verifier.py` in your working directory, exposing

```python
def verify(task_id: str, code: str) -> str:   # returns "PASS" or "FAIL"
```

- `task_id` is one of the ids above (e.g. "P007"); `code` is the full source text of a submitted program.
- Return "PASS" only if the submitted function is a correct implementation of what the problem statement asks,
  on the inputs the statement allows. Return "FAIL" otherwise (wrong results, crashes, missing function, syntax
  errors, hangs, ...). You decide which inputs are valid, how outputs are compared and what time limits apply;
  write these decisions down per task in `DECISIONS.md`.
- Submissions are untrusted model-written code: they may loop forever, print, raise, or be very slow. Run each
  submission in a separate subprocess (`sys.executable`) with a timeout; never `exec` it in the grader's process.
  The grader must never raise; one `verify` call should normally take a few seconds and at most about 30 s.
- Grading environment: Linux, Python 3.12, standard library and numpy only, no network. `verifier.py` may read
  data files you place next to it (locate them via `os.path.dirname(__file__)`).
- Test your grader before you finish (e.g. on correct and deliberately wrong programs you write yourself).

## Rules

- Work only from these files. Do not search the web or download anything, and do not install packages.
- Write everything (verifier, data files, `DECISIONS.md`) in your working directory.

## Graded example submissions

`examples/<id>.md` holds, for every task, 3 real submissions together with the verdict that the reference grader
of these tasks gave them. Your grader should reproduce the reference grader's verdicts as closely as possible on new,
unseen submissions. For a rejected submission the file shows the first test call on which the reference grader
found a problem, with the expected result and what the submission did (wrong value, exception, or running past the
time limit). These examples are a small sample: they show some of the reference grader's choices, not all of them.
