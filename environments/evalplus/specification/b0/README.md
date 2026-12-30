# Function-level coding tasks: build the hidden grader

Each file in `tasks/` is the complete problem statement a programmer receives: a Python function signature with a
docstring (and sometimes doctest-style examples). A programmer answers a task by submitting a Python program that
defines that function (helper functions, imports and extra code are allowed).

Task ids in this batch: P001, P003, P021, P044, P045, P049, P051, P068, P079, P087, P091, P097, P108, P117, P122, P129, P140, P142, P148, P150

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
