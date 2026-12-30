"""Validator for the vertex_cover task (minimum vertex cover of an undirected graph).

The submission must be a list of distinct node indices in [0, n) such that every edge (A[i][j] = 1 or
A[j][i] = 1, i != j; a self-loop A[i][i] = 1 forces i into the cover) has an endpoint in the set, and its size
must equal the minimum cover size, computed exactly with OR-tools CP-SAT (hinted with the submitted cover).
Any minimum cover is accepted, in any order.
"""
import numbers

import numpy as np

_TIME_LIMIT = 1800.0


def _as_int_list(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.size == 0:
        return []
    if a.dtype.kind in "iu":
        return [int(v) for v in a]
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return [int(v) for v in a]
    if a.dtype.kind == "O":
        out = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
            out.append(int(e))
        return out
    return None


def _min_cover_size(n, edges, forced, hint):
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{i}") for i in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[i], x[j]])
    for i in forced:
        model.Add(x[i] == 1)
    model.Minimize(sum(x))
    for i in range(n):
        model.AddHint(x[i], i in hint)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = _TIME_LIMIT
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return int(round(solver.ObjectiveValue()))
    return None


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    sel = _as_int_list(solution)
    if sel is None:
        return False
    if len(set(sel)) != len(sel) or any(v < 0 or v >= n for v in sel):
        return False
    B = (A != 0)
    forced = [i for i in range(n) if B[i, i]]
    U = np.triu(B | B.T, 1)
    I, J = np.nonzero(U)
    chosen = np.zeros(n, dtype=bool)
    chosen[sel] = True
    if not np.all(chosen[I] | chosen[J]):
        return False
    if forced and not np.all(chosen[forced]):
        return False
    if I.size == 0:
        return len(sel) == len(forced)
    best = _min_cover_size(n, list(zip(I.tolist(), J.tolist())), forced, set(sel))
    if best is None:
        return False
    return len(sel) <= best
