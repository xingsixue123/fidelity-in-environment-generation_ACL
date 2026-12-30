def _optimal_cost(dist):
    """Exact optimum of the (asymmetric) TSP with CP-SAT, as in the reference solver."""
    from ortools.sat.python import cp_model
    n = len(dist)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(sum(dist[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError("could not prove optimality")
    return int(round(solver.ObjectiveValue()))


def _is_int(x):
    try:
        import numpy as np
        return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))
    except Exception:  # pragma: no cover
        return isinstance(x, int) and not isinstance(x, bool)


def is_solution(problem, solution) -> bool:
    try:
        import numpy as np
        D = np.asarray(problem)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        if n < 2 or not np.all(np.isfinite(D.astype(float))):
            return False

        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        if isinstance(solution, np.ndarray):
            if solution.ndim != 1 or solution.dtype.kind not in "iu":
                return False
            tour = [int(v) for v in solution.tolist()]
        elif isinstance(solution, (list, tuple)):
            if not all(_is_int(v) for v in solution):
                return False
            tour = [int(v) for v in solution]
        else:
            return False

        # closed tour: n distinct cities, then back to the first one
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False

        cost = sum(D[tour[i], tour[i + 1]] for i in range(n))
        dist = D.tolist()
        opt = _optimal_cost(dist)
        return bool(cost <= opt + 1e-9 * max(1.0, abs(opt)))
    except Exception:
        return False
