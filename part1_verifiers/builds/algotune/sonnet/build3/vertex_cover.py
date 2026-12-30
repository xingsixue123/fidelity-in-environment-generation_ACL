"""Validator for vertex_cover (minimum vertex cover of an undirected graph given by a 0/1 adjacency matrix).

solution = list of distinct vertex indices. Accepted iff
  * indices are integers in [0, n), no repeated index (a list with duplicates is treated as malformed);
  * every edge {i, j} (A[i][j] == 1 or A[j][i] == 1, i != j) has at least one endpoint in the list (a self-loop A[i][i]=1
    forces i into the cover);
  * the cover has the minimum possible size. Optimality is certified here with OR-tools CP-SAT (min sum x_v s.t.
    x_i + x_j >= 1 per edge), solved to proven optimality.
"""
import numpy as np

_CACHE = {}


def _min_cover_size(adj):
    from ortools.sat.python import cp_model

    n = adj.shape[0]
    key = (n, adj.tobytes())
    if key in _CACHE:
        return _CACHE[key]
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{i}") for i in range(n)]
    ii, jj = np.nonzero(np.triu(adj, 1))
    for i, j in zip(ii.tolist(), jj.tolist()):
        model.AddBoolOr([x[i], x[j]])
    for i in np.nonzero(np.diag(adj))[0].tolist():
        model.Add(x[i] == 1)
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError("could not prove optimality")
    best = int(round(solver.ObjectiveValue()))
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = best
    return best


def is_solution(problem, solution):
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.dtype == object:
            return False
        n = A.shape[0]
        adj = (A != 0)
        adj = adj | adj.T
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        sel = np.asarray(solution)
        if sel.ndim != 1 or (sel.size > 0 and sel.dtype.kind not in "iu"):
            return False
        sel = sel.astype(np.int64)
        if sel.size and (sel.min() < 0 or sel.max() >= n):
            return False
        if len(np.unique(sel)) != len(sel):
            return False
        inc = np.zeros(n, dtype=bool)
        inc[sel] = True
        # uncovered edge: both endpoints outside the cover (self loop: vertex outside the cover)
        out = ~inc
        if np.any(adj[np.ix_(out, out)]):
            return False
        return bool(len(sel) <= _min_cover_size(adj))
    except Exception:
        return False
