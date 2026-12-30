import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or len(D) < 1 or not np.all(np.isfinite(D)):
            return False
        n = len(D)
        tour = np.asarray(solution)
        if tour.ndim != 1 or len(tour) != n + 1 or np.any(tour != np.round(tour)):
            return False
        tour = tour.astype(int)
        if tour[0] != tour[-1]:
            return False
        if set(tour[:-1].tolist()) != set(range(n)) or len(set(tour[:-1].tolist())) != n:
            return False
        length = float(sum(D[tour[i], tour[i + 1]] for i in range(n)))

        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, var) for ((i, j), var) in x.items()])
        model.Minimize(sum(int(D[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        optimum = float(solver.ObjectiveValue())
        return abs(length - optimum) <= 1e-6 * max(1.0, abs(optimum))
    except Exception:
        return False
