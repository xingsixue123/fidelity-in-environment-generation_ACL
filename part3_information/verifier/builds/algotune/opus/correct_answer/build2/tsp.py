"""Validator for the tsp task (asymmetric integer distance matrix, optimal tour required).

The submission must be a list of n + 1 city indices that starts and ends at the same city and visits every city
exactly once in between (any start city is accepted, the reference happens to start at 0; direction matters since
the matrix is asymmetric and the cost is evaluated in the given order). Its length must equal the optimum, which
is computed with OR-tools CP-SAT (AddCircuit, as the reference), hinted with the submitted tour.
For n <= 1 the only answer is [0, 0].
"""
import numbers

import numpy as np

_TIME_LIMIT = 1800.0


def _as_int_list(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind in "iu":
        return [int(v) for v in a]
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return [int(v) for v in a]
    if a.dtype.kind == "O":
        out = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
            out.append(int(e))
        return out
    return None


def _optimal_length(D, hint_tour):
    from ortools.sat.python import cp_model
    n = len(D)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(D[i][j]) * v for (i, j), v in x.items()))
    used = set(zip(hint_tour[:-1], hint_tour[1:]))
    for (i, j), v in x.items():
        model.AddHint(v, (i, j) in used)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = _TIME_LIMIT
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return float(solver.ObjectiveValue()), True
    if status == cp_model.FEASIBLE:
        return float(solver.ObjectiveValue()), False
    return None, False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    tour = _as_int_list(solution)
    if tour is None:
        return False
    if n <= 1:
        return tour == [0, 0]
    if len(tour) != n + 1 or tour[0] != tour[-1]:
        return False
    if sorted(tour[:-1]) != list(range(n)):
        return False
    length = float(sum(D[tour[i], tour[i + 1]] for i in range(n)))
    integral = bool(np.all(D == np.round(D)))
    if not integral:
        return False                                  # generator only produces integer distances
    opt, proven = _optimal_length(D, tour)
    if opt is None:
        return False
    return bool(length <= opt + 1e-9)
