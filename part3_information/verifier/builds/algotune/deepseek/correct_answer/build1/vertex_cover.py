import numpy as np
from ortools.sat.python import cp_model


_cache = {}


def _minimum_cover_size(adjacency):
    key = adjacency.tobytes()
    if key in _cache:
        return _cache[key]
    n = adjacency.shape[0]
    model = cp_model.CpModel()
    x = [model.NewBoolVar("") for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if adjacency[i, j] or adjacency[j, i]:
                model.AddBoolOr([x[i], x[j]])
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    value = int(round(solver.ObjectiveValue())) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else -1
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = value
    return value


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem, dtype=float)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        n = adjacency.shape[0]
        if not np.all(np.isfinite(adjacency)):
            return False
        raw = np.asarray(solution)
        if raw.ndim != 1:
            return False
        as_float = np.asarray(raw, dtype=float)
        if not np.all(np.isfinite(as_float)) or np.any(np.abs(as_float - np.round(as_float)) > 1e-9):
            return False
        selected = np.round(as_float).astype(int)
        if np.unique(selected).size != selected.size:
            return False
        if np.any(selected < 0) or np.any(selected >= n):
            return False
        covered = np.zeros(n, dtype=bool)
        covered[selected] = True
        for i in range(n):
            for j in range(i + 1, n):
                if (adjacency[i, j] or adjacency[j, i]) and not (covered[i] or covered[j]):
                    return False
        optimum = _minimum_cover_size(adjacency)
        return optimum >= 0 and selected.size == optimum
    except Exception:
        return False
