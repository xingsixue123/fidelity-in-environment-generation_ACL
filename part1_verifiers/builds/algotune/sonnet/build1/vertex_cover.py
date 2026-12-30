"""Validator for vertex_cover: the returned list of vertex indices must cover every edge and have the minimum possible
size (the optimum is computed exactly with OR-tools CP-SAT). Duplicated / out-of-range indices are rejected."""
import numpy as np


def _min_cover_size(A):
    from ortools.sat.python import cp_model
    n = A.shape[0]
    model = cp_model.CpModel()
    x = [model.NewBoolVar('x%d' % i) for i in range(n)]
    iu, ju = np.nonzero(np.triu(A, 1))
    for i, j in zip(iu.tolist(), ju.tolist()):
        model.AddBoolOr([x[i], x[j]])
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 1
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution):
    try:
        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        A = (A != 0)
        # the graph is undirected: an edge exists if either entry is set (the input is symmetric anyway)
        A = A | A.T
        np.fill_diagonal(A, False)
        if isinstance(solution, (set, frozenset)):
            solution = sorted(solution)
        if isinstance(solution, (dict, str, bytes)) or solution is None:
            return False
        sel = np.asarray(solution)
        if sel.size == 0:
            sel = np.zeros(0, dtype=np.int64)
        elif sel.ndim != 1 or sel.dtype.kind not in 'iu':
            return False
        sel = sel.astype(np.int64)
        if sel.size and (sel.min() < 0 or sel.max() >= n):
            return False
        if len(set(sel.tolist())) != sel.size:
            return False
        inset = np.zeros(n, dtype=bool)
        inset[sel] = True
        # every edge must have an endpoint in the set
        uncovered = A & (~inset[:, None]) & (~inset[None, :])
        if uncovered.any():
            return False
        opt = _min_cover_size(A.astype(np.int8))
        if opt is None:
            return False
        return bool(sel.size <= opt)
    except Exception:
        return False
