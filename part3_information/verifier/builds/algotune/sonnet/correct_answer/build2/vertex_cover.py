import numpy as np


def _int_list(x):
    """List/array of integers (no bools, no non-integral floats) -> int64 ndarray, else None."""
    if x is None or isinstance(x, (str, bytes, dict, set, frozenset)):
        return None
    a = np.asarray(list(x) if isinstance(x, (tuple, range)) else x)
    if a.ndim != 1:
        if a.size == 0:
            return np.zeros(0, dtype=np.int64)
        return None
    if a.size == 0:
        return np.zeros(0, dtype=np.int64)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f" and np.all(np.isfinite(a)) and np.all(a == np.round(a)):
        return a.astype(np.int64)
    return None


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.dtype.kind not in "biuf":
            return False
        n = A.shape[0]
        adj = (A != 0)
        adj = adj | adj.T
        sel = _int_list(solution)
        if sel is None:
            return False
        if sel.size and (sel.min() < 0 or sel.max() >= n):
            return False
        if len(np.unique(sel)) != len(sel):
            return False
        x = np.zeros(n, dtype=bool)
        x[sel] = True
        # every edge (including self loops) must have an endpoint in the set
        uncovered = adj & (~x[:, None]) & (~x[None, :])
        if uncovered.any():
            return False
        size = int(x.sum())
        iu = np.triu_indices(n)
        ei, ej = iu[0][adj[iu]], iu[1][adj[iu]]
        if len(ei) == 0:
            return size == 0
        # optimality: there is no vertex cover with fewer vertices (exact CP-SAT proof)
        if size == 0:
            return True
        from ortools.sat.python import cp_model
        model = cp_model.CpModel()
        v = [model.NewBoolVar(f"x{i}") for i in range(n)]
        for a, b in zip(ei.tolist(), ej.tolist()):
            if a == b:
                model.Add(v[a] == 1)
            else:
                model.AddBoolOr([v[a], v[b]])
        model.Add(sum(v) <= size - 1)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 8
        solver.parameters.random_seed = 1
        status = solver.Solve(model)
        if status == cp_model.INFEASIBLE:
            return True
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        return False
    except Exception:
        return False
