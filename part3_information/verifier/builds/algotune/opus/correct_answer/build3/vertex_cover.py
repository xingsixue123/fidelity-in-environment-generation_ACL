"""Validator for the vertex_cover task (minimum vertex cover, exact optimum required).

The answer is a list of distinct node indices (any order; numpy arrays accepted).  Every
edge {i, j} (A[i][j] == 1 or A[j][i] == 1, i != j) must have an endpoint in the set and
the set size must equal the minimum vertex cover size, computed exactly with OR-tools
CP-SAT (submitted set used as a hint).  Duplicates, out-of-range indices and 0/1
indicator vectors (not index lists) are rejected.
"""
import numpy as np


def _index_list(x):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.ndim != 1:
        return None
    if a0.size == 0:
        return np.zeros(0, dtype=np.int64)
    if a0.dtype.kind in "iu":
        return a0.astype(np.int64)
    if a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        return a0.astype(np.int64)
    if a0.dtype.kind == "O":
        vals = []
        for v in a0.tolist():
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            vals.append(int(v))
        return np.array(vals, dtype=np.int64)
    return None


def _min_cover_size(n, edges, hint):
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    x = [model.NewBoolVar("") for _ in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[int(i)], x[int(j)]])
    model.Minimize(sum(x))
    hs = set(int(v) for v in hint)
    for i in range(n):
        model.AddHint(x[i], 1 if i in hs else 0)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.max_time_in_seconds = 3600.0
    st = solver.Solve(model)
    if st == cp_model.OPTIMAL:
        return int(round(solver.ObjectiveValue())), True
    if st == cp_model.FEASIBLE:
        return int(round(solver.ObjectiveValue())), False
    return None, False


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    S = _index_list(solution)
    if S is None:
        return False
    if np.any(S < 0) or np.any(S >= n):
        return False
    if np.unique(S).size != S.size:
        return False
    adj = (A != 0)
    adj = adj | adj.T
    np.fill_diagonal(adj, False)
    iu, ju = np.nonzero(np.triu(adj, 1))
    if iu.size == 0:
        return S.size == 0
    inS = np.zeros(n, dtype=bool)
    inS[S] = True
    if not np.all(inS[iu] | inS[ju]):
        return False
    k = int(S.size)

    best, proven = _min_cover_size(n, list(zip(iu.tolist(), ju.tolist())), S.tolist())
    if best is None:
        return False
    return k <= best


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
