import numpy as np

_OPT_CACHE = {}


def _optimal_cost(dist):
    key = dist.tobytes()
    cached = _OPT_CACHE.get(key)
    if cached is not None:
        return cached[0]
    from ortools.sat.python import cp_model
    n = dist.shape[0]
    if n <= 1:
        return 0.0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar('') for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(dist[i, j]) * v for (i, j), v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError
    cost = float(solver.ObjectiveValue())
    # cache keyed by the matrix bytes (hold the ndarray alive implicitly via bytes value)
    if len(_OPT_CACHE) > 64:
        _OPT_CACHE.clear()
    _OPT_CACHE[key] = (cost, dist.shape)
    return cost


def is_solution(problem, solution) -> bool:
    try:
        dist = np.asarray(problem, dtype=float)
        if dist.ndim != 2 or dist.shape[0] != dist.shape[1] or not np.all(np.isfinite(dist)):
            return False
        n = dist.shape[0]
        if n < 2:
            return False
        route_raw = solution
        route = np.asarray(route_raw)
        if route.ndim != 1 or route.size != n + 1:
            return False
        if route.dtype == bool or not np.all(np.isfinite(route.astype(float))):
            return False
        r = route.astype(np.int64)
        if np.max(np.abs(route.astype(float) - r)) > 1e-9:
            return False
        if r[0] != 0 or r[-1] != 0:
            return False
        middle = r[:-1]
        if sorted(middle.tolist()) != list(range(n)):
            return False
        if any(r[i] == r[i + 1] for i in range(n)):
            return False
        cost = float(sum(dist[r[i], r[i + 1]] for i in range(n)))
        opt = _optimal_cost(dist)
        return cost <= opt + 1e-7 * (1.0 + abs(opt))
    except Exception:
        return False
