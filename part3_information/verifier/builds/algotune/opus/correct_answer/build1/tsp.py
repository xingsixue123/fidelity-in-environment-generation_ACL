"""Validator for the tsp task (asymmetric distance matrix).

The answer must be a closed tour [c0, c1, ..., c_{n-1}, c0]: n + 1 integer city indices, first == last, and the
first n entries a permutation of 0..n-1 (any origin city is accepted; direction matters because the matrix is
asymmetric).  Its length must equal the optimal tour length, which is computed with OR-tools CP-SAT (AddCircuit,
the same model as the reference), warm-started with the submitted tour.  A cheap assignment-problem lower bound is
used first: a tour whose length equals that bound is optimal without running CP-SAT.
"""
import math

import numpy as np


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        raise TypeError
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and math.isfinite(float(x)) and float(x) == int(x):
        return int(x)
    raise TypeError


def _optimal_cost(D, hint_tour):
    """Return (optimal_cost, proven) using CP-SAT; costs are integers (scaled if necessary)."""
    from ortools.sat.python import cp_model
    n = D.shape[0]
    if np.all(D == np.round(D)):
        C = np.round(D).astype(np.int64)
        scale = 1.0
    else:
        scale = 1e6 / max(1.0, float(np.max(np.abs(D))))
        C = np.round(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(C[i, j]) * v for (i, j), v in x.items()))
    if hint_tour is not None:
        succ = {hint_tour[k]: hint_tour[k + 1] for k in range(n)}
        for (i, j), v in x.items():
            model.AddHint(v, 1 if succ.get(i) == j else 0)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 1800.0
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return solver.ObjectiveValue() / scale, True, scale
    if status == cp_model.FEASIBLE:
        return solver.BestObjectiveBound() / scale, False, scale
    return None, False, scale


def is_solution(problem, solution) -> bool:
    try:
        return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1:
            return False
        solution = solution.tolist()
    if not isinstance(solution, (list, tuple)):
        return False
    tour = [_as_int(c) for c in list(solution)]
    if n <= 1:
        return tour == [0, 0] or (n == 1 and tour == [0, 0])
    if len(tour) != n + 1 or tour[0] != tour[-1]:
        return False
    if sorted(tour[:-1]) != list(range(n)):
        return False
    cost = float(sum(D[tour[k], tour[k + 1]] for k in range(n)))
    tol = 1e-9 * max(1.0, abs(cost))

    # Assignment lower bound (every tour is an assignment without fixed points)
    from scipy.optimize import linear_sum_assignment
    big = float(np.max(np.abs(D))) * (n + 1) + 1.0
    M = D.copy()
    np.fill_diagonal(M, big)
    r, c = linear_sum_assignment(M)
    lb = float(M[r, c].sum())
    if cost <= lb + tol:
        return True

    opt, proven, scale = _optimal_cost(D, tour)
    if opt is None:
        return False
    if proven:
        return cost <= opt + tol + (0.5 / scale if scale != 1.0 else 0.0) * n
    return cost <= opt + tol  # only accept when it matches the proven lower bound
