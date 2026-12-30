import numpy as np


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _optimal_cost(D, n):
    """Exact minimum tour cost (directed / asymmetric TSP) via CP-SAT's circuit constraint (integer distances)."""
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D[i][j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_workers = 8
    solver.parameters.max_time_in_seconds = 600.0
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return int(round(solver.ObjectiveValue()))
    return None


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] < 1 or not np.all(np.isfinite(D.astype(np.float64))):
            return False
        n = D.shape[0]
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        if isinstance(solution, np.ndarray):
            if solution.ndim != 1 or solution.dtype.kind not in "iu":
                return False
            tour = [int(v) for v in solution.tolist()]
        else:
            if not isinstance(solution, (list, tuple)) or not all(_is_int(v) for v in solution):
                return False
            tour = [int(v) for v in solution]
        if n == 1:
            return tour == [0, 0]
        # closed tour: n + 1 entries, returns to the city it started from, visits every other city exactly once
        # (the origin is not fixed by the description, so any rotation of an optimal tour is a correct answer)
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False
        cost = sum(int(D[a][b]) if float(D[a][b]).is_integer() else float(D[a][b]) for a, b in zip(tour[:-1], tour[1:]))
        opt = _optimal_cost(D, n)
        if opt is None:
            return False
        return bool(cost <= opt + 1e-9)
    except Exception:
        return False
