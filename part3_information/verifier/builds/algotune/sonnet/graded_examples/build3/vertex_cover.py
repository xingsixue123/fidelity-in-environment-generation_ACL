import numpy as np


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _min_cover_size(edges, n):
    """Exact minimum vertex cover size (CP-SAT, HiGHS MILP as fallback)."""
    if not edges:
        return 0
    try:
        from ortools.sat.python import cp_model
        m = cp_model.CpModel()
        x = [m.NewBoolVar(f"x{i}") for i in range(n)]
        for u, v in edges:
            m.AddBoolOr([x[u], x[v]])
        m.Minimize(sum(x))
        s = cp_model.CpSolver()
        s.parameters.num_workers = 8
        s.parameters.max_time_in_seconds = 600.0
        st = s.Solve(m)
        if st == cp_model.OPTIMAL:
            return int(round(s.ObjectiveValue()))
    except Exception:
        pass
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix
    rows = np.repeat(np.arange(len(edges)), 2)
    cols = np.array(edges).reshape(-1)
    A = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(edges), n)).tocsr()
    res = milp(np.ones(n), constraints=LinearConstraint(A, lb=np.ones(len(edges)), ub=np.inf),
               integrality=np.ones(n), bounds=Bounds(0, 1), options={"mip_rel_gap": 0.0})
    if res.status == 0 and res.x is not None:
        return int(round(res.fun))
    return None


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        if isinstance(solution, np.ndarray):
            if solution.ndim != 1 or (solution.size and solution.dtype.kind not in "iu"):
                return False
            sel = [int(v) for v in solution.tolist()]
        else:
            if not isinstance(solution, (list, tuple, set, frozenset)) or not all(_is_int(v) for v in solution):
                return False
            sel = [int(v) for v in solution]
        # distinct, valid vertex indices
        if len(set(sel)) != len(sel) or any(v < 0 or v >= n for v in sel):
            return False
        chosen = np.zeros(n, dtype=bool)
        chosen[sel] = True
        adj = (A != 0)
        adj = np.triu(adj | adj.T, 1)
        eu, ev = np.nonzero(adj)
        # every edge has an endpoint in the set
        if np.any(~(chosen[eu] | chosen[ev])):
            return False
        # and the set is a minimum vertex cover
        opt = _min_cover_size(list(zip(eu.tolist(), ev.tolist())), n)
        if opt is None:
            return False
        return len(sel) <= opt
    except Exception:
        return False
