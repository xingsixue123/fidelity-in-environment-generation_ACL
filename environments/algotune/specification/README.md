# Spec packet: validators for 25 numerical / combinatorial tasks

Each task directory `tasks/<task>/` holds:
- `description.txt`: the task description that solvers receive (input and output format, what a solution is).
- `<task>.py`: the benchmark's task module with the instance generator `generate_problem(n, random_seed)` and the
  reference solver `solve(problem)`. Its validator `is_solution` was removed.

`tasklib/base.py` is a minimal base class so the task modules import (`sys.path.insert(0, "<data>/spec")`).

A Python 3.11 interpreter with the packages the tasks use (numpy, scipy, scikit-learn, cvxpy, networkx, ortools,
faiss, python-sat, highspy) is at `<data>/python`. Use it to generate instances and run the reference.
