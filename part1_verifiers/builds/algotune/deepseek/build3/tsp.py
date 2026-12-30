"""Validator for the travelling-salesman task."""
import numpy as np
from ortools.sat.python import cp_model


def _optimal_cost(D):
    n = len(D)
    if n <= 1:
        return 0
    model = cp_model.CpModel()
    x = {
        (i, j): model.NewBoolVar(f"x[{i},{j}]")
        for i in range(n)
        for j in range(n)
        if i != j
    }
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(
        sum(D[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j)
    )
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=float)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        if not np.all(np.isfinite(D)):
            return False
        raw_tour = np.asarray(solution).reshape(-1)
        tour = []
        for v in raw_tour:
            if isinstance(v, (bool, np.bool_)):
                return False
            fv = float(v)
            if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
                return False
            tour.append(int(round(fv)))
        if len(tour) != n + 1:
            return False
        # A tour is a closed Hamiltonian cycle; there is no distinguished start
        # city in the input, so any rotation of the reference tour is valid.
        if tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False

        cost = 0.0
        for a, b in zip(tour[:-1], tour[1:]):
            if a < 0 or a >= n or b < 0 or b >= n:
                return False
            cost += D[a, b]

        ref = _optimal_cost(D)
        if ref is None:
            return False
        return cost <= ref + 1e-6
    except Exception:
        return False
