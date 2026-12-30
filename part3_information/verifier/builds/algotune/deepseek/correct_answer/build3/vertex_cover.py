import numpy as np

_OPT_CACHE = {}


def _min_cover_size(adj):
    key = adj.tobytes()
    cached = _OPT_CACHE.get(key)
    if cached is not None:
        return cached
    from ortools.sat.python import cp_model
    n = adj.shape[0]
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if adj[i, j] or adj[j, i]]
    if not edges:
        return 0
    model = cp_model.CpModel()
    x = [model.NewBoolVar('') for _ in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[i], x[j]])
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError
    size = int(round(float(solver.ObjectiveValue())))
    if len(_OPT_CACHE) > 64:
        _OPT_CACHE.clear()
    _OPT_CACHE[key] = size
    return size


def is_solution(problem, solution) -> bool:
    try:
        adj = np.asarray(problem, dtype=float)
        if adj.ndim != 2 or adj.shape[0] != adj.shape[1] or not np.all(np.isfinite(adj)):
            return False
        n = adj.shape[0]
        raw = solution
        sel_arr = np.asarray(raw)
        if sel_arr.ndim != 1:
            return False
        if sel_arr.dtype == bool or not np.all(np.isfinite(sel_arr.astype(float))):
            return False
        sel = sel_arr.astype(np.int64)
        if np.max(np.abs(sel_arr.astype(float) - sel)) > 1e-9:
            return False
        if np.any(sel < 0) or np.any(sel >= n):
            return False
        if len(set(sel.tolist())) != sel.size:
            return False
        chosen = np.zeros(n, dtype=bool)
        chosen[sel] = True
        for i in range(n):
            for j in range(i + 1, n):
                if (adj[i, j] or adj[j, i]) and not (chosen[i] or chosen[j]):
                    return False
        opt = _min_cover_size(adj)
        return int(sel.size) == opt
    except Exception:
        return False
