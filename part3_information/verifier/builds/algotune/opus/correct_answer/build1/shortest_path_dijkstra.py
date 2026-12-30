"""Validator for the shortest_path_dijkstra task.

`distance_matrix` must be an n x n array of all-pairs shortest path lengths in the undirected graph given in CSR
form.  Unreachable pairs may be marked with None or +inf (both accepted); finite entries must match
scipy.sparse.csgraph.shortest_path within rtol 1e-9 (+ atol 1e-9).  NaN, negative or missing entries are rejected.
"""
import math

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph

RTOL = 1e-9
ATOL = 1e-9


def _to_matrix(D, n):
    """Return float matrix with None -> +inf, or None if malformed."""
    if D is None or isinstance(D, (str, bytes, dict, set)):
        return None
    if isinstance(D, np.ndarray) and D.dtype != object:
        if D.dtype.kind not in "iuf":
            return None
        arr = D.astype(np.float64)
        return arr if arr.shape == (n, n) else None
    if not isinstance(D, (list, tuple, np.ndarray)):
        return None
    rows = list(D)
    if len(rows) != n:
        return None
    # fast path: plain numeric rows without None/NaN
    try:
        fast = np.array(rows)
        if fast.shape == (n, n) and fast.dtype.kind in "iuf":
            return fast.astype(np.float64)
    except Exception:
        pass
    out = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(rows):
        if row is None or isinstance(row, (str, bytes, dict, set)):
            return None
        if isinstance(row, np.ndarray) and row.dtype != object:
            if row.dtype.kind not in "iuf" or row.shape != (n,):
                return None
            out[i] = row
            continue
        if isinstance(row, np.ndarray):
            row = row.tolist()
        if not isinstance(row, (list, tuple)):
            return None
        row = list(row)
        if len(row) != n:
            return None
        for j, v in enumerate(row):
            if v is None:
                out[i, j] = math.inf
            elif isinstance(v, (bool, np.bool_, str, bytes)):
                return None
            else:
                out[i, j] = float(v)
    return out


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    shape = tuple(int(s) for s in problem["shape"])
    n = shape[0]
    G = scipy.sparse.csr_matrix(
        (np.asarray(problem["data"], dtype=np.float64), np.asarray(problem["indices"]), np.asarray(problem["indptr"])),
        shape=shape)
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = _to_matrix(solution["distance_matrix"], n)
    if D is None:
        return False
    if np.any(np.isnan(D)) or np.any(D < 0) or np.any(np.isneginf(D)):
        return False
    if n == 0:
        return True
    ref = scipy.sparse.csgraph.shortest_path(csgraph=G, method="D", directed=False)
    inf_ref = np.isinf(ref)
    inf_sol = np.isinf(D)
    if not np.array_equal(inf_ref, inf_sol):
        return False
    fin = ~inf_ref
    if not np.all(np.abs(D[fin] - ref[fin]) <= ATOL + RTOL * np.abs(ref[fin])):
        return False
    return True
