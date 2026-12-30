"""Validator for the travelling salesman task."""
import numpy as np
from ortools.sat.python import cp_model


def _optimal_tour_cost(D):
    n = D.shape[0]
    if n <= 1:
        return 0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, var) for (i, j), var in x.items()])
    model.Minimize(sum(int(D[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=float)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        tour = np.asarray(solution)
        if tour.ndim != 1 or len(tour) != n + 1:
            return False
        if not np.all(np.isfinite(tour)):
            return False
        if np.max(np.abs(tour - np.round(tour))) > 1e-9:
            return False
        tour = tour.astype(np.int64)
        if tour[0] != tour[-1]:
            return False
        middle = tour[:-1]
        if len(np.unique(middle)) != n:
            return False
        if set(int(v) for v in middle) != set(range(n)):
            return False

        cost = float(sum(D[tour[i], tour[i + 1]] for i in range(n)))
        optimum = _optimal_tour_cost(D)
        if optimum is None:
            return False
        if cost > optimum + 1e-6 * max(1.0, abs(optimum)):
            return False
        return True
    except Exception:
        return False
