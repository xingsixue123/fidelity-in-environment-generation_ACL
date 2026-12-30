"""Validator for the travelling salesman task."""
import numpy as np
from ortools.sat.python import cp_model


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _reference_optimum(D):
    n = D.shape[0]
    if n <= 1:
        return 0.0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f'x[{i},{j}]')
         for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(sum(float(D[i, j]) * x[i, j]
                       for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    try:
        status = solver.Solve(model)
    except Exception:
        return None
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    try:
        return float(solver.ObjectiveValue())
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=float)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] < 2:
            return False
        if not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]
        if not _is_seq(solution):
            return False
        raw = list(solution)
        if len(raw) != n + 1:
            return False
        tour = []
        for v in raw:
            if isinstance(v, (bool, np.bool_)):
                return False
            # TSP tour entries must be genuine integers, not integral floats.
            if not isinstance(v, (int, np.integer)):
                return False
            iv = int(v)
            if iv < 0 or iv >= n:
                return False
            tour.append(iv)
        if tour[0] != 0 or tour[-1] != 0:
            return False
        if sorted(tour[1:-1]) != list(range(1, n)):
            return False
        cost = 0.0
        for a, b in zip(tour[:-1], tour[1:]):
            d = float(D[a, b])
            if not np.isfinite(d) or d <= 0.0:
                return False
            cost += d
        optimum = _reference_optimum(D)
        if optimum is None:
            return False
        return cost <= optimum + 1e-6
    except Exception:
        return False
