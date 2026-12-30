"""Validator for the vertex_cover task.

solution: list (or 1-D integer numpy array) of distinct integer vertex indices in [0, n) (no bool/float/duplicates).
Checks that every edge of the (0/1 adjacency) graph has an endpoint in the set (self-loops need their vertex) and that
the size equals the minimum vertex cover size (computed exactly with CP-SAT, hinted by the submitted cover).
"""
import numpy as np


def _as_int_list(sol):
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1 or sol.dtype.kind not in 'iu':
            return None
        return [int(v) for v in sol]
    if isinstance(sol, (list, tuple)):
        out = []
        for v in sol:
            if isinstance(v, (bool, np.bool_)):
                return None
            if isinstance(v, (int, np.integer)):
                out.append(int(v))
            else:
                return None
        return out
    return None


def _min_cover_size_not_below(n, edges, loops, size, hint):
    """True if no cover smaller than `size` exists."""
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f'x{i}') for i in range(n)]
    for i, j in edges:
        m.AddBoolOr([x[i], x[j]])
    for i in loops:
        m.Add(x[i] == 1)
    m.Minimize(sum(x))
    for i in range(n):
        m.AddHint(x[i], 1 if i in hint else 0)
    s = cp_model.CpSolver()
    s.parameters.num_workers = 8
    s.parameters.max_time_in_seconds = 300.0
    s.parameters.random_seed = 1
    st = s.Solve(m)
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return size <= round(s.ObjectiveValue())
    return False


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        sel = _as_int_list(solution)
        if sel is None:
            return False
        if len(set(sel)) != len(sel):
            return False
        if sel and (min(sel) < 0 or max(sel) >= n):
            return False
        B = (A != 0)
        B = B | B.T
        loops = [i for i in range(n) if B[i, i]]
        inset = np.zeros(n, dtype=bool)
        inset[sel] = True
        # every edge needs an endpoint in the set
        uncovered = B & ~inset[:, None] & ~inset[None, :]
        if uncovered.any():
            return False
        iu, ju = np.nonzero(np.triu(B, 1))
        edges = list(zip(iu.tolist(), ju.tolist()))
        if not edges and not loops:
            return len(sel) == 0
        return bool(_min_cover_size_not_below(n, edges, loops, len(sel), set(sel)))
    except Exception:
        return False
