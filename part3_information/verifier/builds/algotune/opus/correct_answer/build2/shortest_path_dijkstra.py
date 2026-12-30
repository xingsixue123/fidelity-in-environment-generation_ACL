"""Validator for the shortest_path_dijkstra task (all-pairs shortest paths, undirected weighted graph in CSR).

The submitted n x n distance matrix must equal the true all-pairs shortest-path distances (computed with
scipy.sparse.csgraph, undirected, exactly like the reference). Unreachable pairs may be given as None or
+inf (float('inf'), np.inf, or the strings 'inf'/'infinity' are NOT accepted - only real infinities and None).
"""
import numbers

import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import shortest_path

_RTOL = 1e-9
_ATOL = 1e-9


def _distance_matrix(x, n):
    """float64 (n, n) array with +inf for unreachable entries, or None if malformed."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind in "biuf":
        a = x.astype(np.float64)
        if a.shape != (n, n) or np.any(np.isnan(a)) or np.any(a == -np.inf):
            return None
        return a
    if len(x) != n:
        return None
    a = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(x):
        if isinstance(row, np.ndarray) and row.dtype.kind in "biuf":
            if row.shape != (n,):
                return None
            a[i] = row
            continue
        if isinstance(row, (str, bytes, bytearray, dict, set, frozenset)) or len(row) != n:
            return None
        for j, v in enumerate(row):
            if v is None:
                a[i, j] = np.inf
            elif isinstance(v, numbers.Real) and not isinstance(v, (bool, np.bool_)):
                a[i, j] = float(v)
            else:
                return None
    if np.any(np.isnan(a)) or np.any(a == -np.inf):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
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
    D = _distance_matrix(solution["distance_matrix"], n)
    if D is None:
        return False
    if n == 0:
        return True
    ref = shortest_path(G, method="D", directed=False)
    inf_ref = np.isinf(ref)
    if not np.array_equal(inf_ref, np.isinf(D)):
        return False
    fin = ~inf_ref
    diff = np.abs(D[fin] - ref[fin])
    return bool(np.all(diff <= _ATOL + _RTOL * np.abs(ref[fin])))
