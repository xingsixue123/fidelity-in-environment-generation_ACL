"""Validator for the vertex_cover task.

Accepted: a list (or 1-D array) of distinct integer vertex indices in [0, n) such that every edge of the
(symmetrised) adjacency matrix has at least one endpoint in the set, and whose size is minimum. Minimality is
proved with a SAT call (pysat Minicard, native cardinality constraint): "is there a cover with at most |S|-1
vertices?" must be UNSAT. Any minimum cover is accepted. An empty list is accepted only for edgeless graphs.
"""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _int_list(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.size == 0:
        return np.zeros(0, dtype=np.int64)
    if a.dtype.kind == "O":
        try:
            a = a.astype(np.float64)
        except Exception:
            return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _check(problem, solution):
    A = np.asarray(problem)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    adj = (A != 0)
    adj = adj | adj.T
    np.fill_diagonal(adj, False)
    S = _int_list(solution)
    if S is None:
        return False
    if S.size and (S.min() < 0 or S.max() >= n):
        return False
    if np.unique(S).shape[0] != S.shape[0]:
        return False
    inS = np.zeros(n, dtype=bool)
    inS[S] = True
    iu, ju = np.nonzero(np.triu(adj, 1))
    if np.any(~inS[iu] & ~inS[ju]):
        return False
    k = int(S.shape[0])
    if iu.size == 0:
        return k == 0
    if k == 0:
        return False
    # minimality: no vertex cover of size <= k - 1
    from pysat.solvers import Minicard
    with Minicard() as solver:
        for a, b in zip(iu.tolist(), ju.tolist()):
            solver.add_clause([a + 1, b + 1])
        solver.add_atmost(list(range(1, n + 1)), k - 1)
        sat = solver.solve()
    return not sat
