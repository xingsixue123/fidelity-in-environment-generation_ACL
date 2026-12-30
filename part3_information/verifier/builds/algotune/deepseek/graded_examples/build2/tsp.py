import numpy as np
from ortools.sat.python import cp_model


def _optimal_cost(D):
    n = len(D)
    if n <= 1:
        return 0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f'x[{i},{j}]') for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D[i][j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        tour = np.asarray(solution)
        if tour.ndim != 1 or tour.size != n + 1:
            return False
        try:
            tf = tour.astype(float)
        except Exception:
            return False
        if not np.all(np.isfinite(tf)) or not np.allclose(tf, np.round(tf), atol=1e-9):
            return False
        t = np.round(tf).astype(np.int64)
        if t[0] != 0 or t[-1] != 0:
            return False
        if sorted(t[:-1].tolist()) != list(range(n)):
            return False
        cost = int(sum(int(D[t[i], t[i + 1]]) for i in range(n)))
        opt = _optimal_cost(D)
        if opt is None:
            return False
        return cost <= opt
    except Exception:
        return False
