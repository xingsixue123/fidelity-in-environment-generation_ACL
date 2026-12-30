"""Validator for the vertex_cover task.

Solution: a list of distinct vertex indices.  Accepted iff it covers every edge {i, j} (i < j,
A[i][j] != 0; the diagonal is ignored as in the reference) and is of minimum size.  Minimality is proven
by showing (exactly, with OR-tools CP-SAT) that no vertex cover with one vertex fewer exists.
"""
import numbers

import numpy as np


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        return None
    if isinstance(x, (numbers.Integral, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and float(x).is_integer():
        return int(x)
    return None


def _smaller_cover_exists(n, edges, size, hint):
    """True iff a vertex cover of size <= size exists (exact)."""
    if size < 0:
        return False
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{i}") for i in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[i], x[j]])
    model.Add(sum(x) <= size)
    for i in range(n):
        model.AddHint(x[i], 1 if i in hint else 0)
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return True
    if status == cp_model.INFEASIBLE:
        return False
    raise RuntimeError("CP-SAT could not decide")


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if solution is None or isinstance(solution, (str, bytes, dict)):
        return False
    sel = [_as_int(v) for v in list(solution)]
    if any(v is None or v < 0 or v >= n for v in sel):
        return False
    if len(set(sel)) != len(sel):
        return False
    chosen = np.zeros(n, dtype=bool)
    chosen[sel] = True

    iu, ju = np.nonzero(np.triu(A != 0, 1))
    if np.any(~chosen[iu] & ~chosen[ju]):
        return False                       # uncovered edge
    if len(sel) == 0:
        return True
    edges = list(zip(iu.tolist(), ju.tolist()))
    return not _smaller_cover_exists(n, edges, len(sel) - 1, set(sel))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
