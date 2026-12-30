"""Validator for vertex_cover: a list of distinct node indices covering every edge of the (symmetric 0/1) adjacency
matrix, whose size equals the minimum vertex cover size (computed exactly with CP-SAT)."""
import hashlib
import numpy as np

_CACHE = {}


def _min_cover_size(edges, n):
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = [model.NewBoolVar('') for _ in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[i], x[j]])
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 1
    solver.parameters.max_time_in_seconds = 600.0
    st = solver.Solve(model)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        s = np.asarray(solution)
        if s.size == 0:
            s = np.zeros(0, dtype=np.int64)
        elif s.ndim != 1 or s.dtype.kind not in 'iuf':
            return False
        if s.dtype.kind == 'f':
            if not np.all(np.isfinite(s)) or np.any(s != np.round(s)):
                return False
        s = s.astype(np.int64)
        if s.size and (s.min() < 0 or s.max() >= n):
            return False
        if len(np.unique(s)) != len(s):
            return False
        adj = (A != 0)
        adj = adj | adj.T
        iu, ju = np.nonzero(np.triu(adj))  # includes self loops (i == j)
        inc = np.zeros(n, dtype=bool)
        inc[s] = True
        if not np.all(inc[iu] | inc[ju]):
            return False
        key = hashlib.sha1(adj.tobytes() + str(adj.shape).encode()).hexdigest()
        if key not in _CACHE:
            if len(_CACHE) > 64:
                _CACHE.clear()
            _CACHE[key] = _min_cover_size(list(zip(iu.tolist(), ju.tolist())), n) if len(iu) else 0
        opt = _CACHE[key]
        if opt is None:
            return False
        return bool(len(s) <= opt)
    except Exception:
        return False
