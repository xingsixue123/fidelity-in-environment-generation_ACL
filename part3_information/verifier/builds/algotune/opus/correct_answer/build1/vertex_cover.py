"""Validator for the vertex_cover task.

The answer must be a list of distinct integer vertex indices in [0, n) that covers every edge (A[i][j] == 1 or
A[j][i] == 1), and its size must equal the minimum vertex cover size.  The minimum is computed exactly with
OR-tools CP-SAT, warm-started with the submitted cover (any minimum cover is accepted).
"""
import math

import numpy as np


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        raise TypeError
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and math.isfinite(float(x)) and float(x) == int(x):
        return int(x)
    raise TypeError


def _min_cover_size(n, edges, hint):
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x{i}") for i in range(n)]
    for i, j in edges:
        model.AddBoolOr([x[i], x[j]])
    model.Minimize(sum(x))
    for i in range(n):
        model.AddHint(x[i], 1 if i in hint else 0)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 1800.0
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return int(round(solver.ObjectiveValue())), True
    if status == cp_model.FEASIBLE:
        return int(math.ceil(solver.BestObjectiveBound() - 1e-9)), False
    return None, False


def is_solution(problem, solution) -> bool:
    try:
        return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if solution is None or isinstance(solution, (str, bytes, dict)):
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1:
            return False
        solution = solution.tolist()
    if not isinstance(solution, (list, tuple, set, frozenset)):
        return False
    sel = [_as_int(v) for v in list(solution)]
    if len(set(sel)) != len(sel):
        return False
    if any(v < 0 or v >= n for v in sel):
        return False
    S = set(sel)
    adj = (A != 0)
    adj = adj | adj.T
    np.fill_diagonal(adj, False)  # self-loops are ignored (generator never creates them)
    iu, ju = np.nonzero(np.triu(adj, 1))
    inset = np.zeros(n, dtype=bool)
    if sel:
        inset[np.array(sel, dtype=np.int64)] = True
    if not np.all(inset[iu] | inset[ju]):
        return False
    if len(iu) == 0:
        return len(sel) == 0
    opt, proven = _min_cover_size(n, list(zip(iu.tolist(), ju.tolist())), S)
    if opt is None:
        return False
    return len(sel) <= opt
