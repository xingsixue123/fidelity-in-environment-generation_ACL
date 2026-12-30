"""Validator for the shortest_path_dijkstra task.

The all-pairs shortest-path matrix is unique, so it is compared entry-wise with
scipy.sparse.csgraph.shortest_path(method='D', directed=False) (the task's reference
semantics: undirected graph).  Unreachable pairs may be given as None or +inf (but not
NaN); reachable pairs must match to a small relative tolerance.
"""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _row_to_float(row, n):
    """Convert one row (list/tuple/array) to float64, mapping None -> +inf; None if invalid."""
    if isinstance(row, np.ndarray):
        if row.dtype.kind in "iuf":
            if row.shape != (n,):
                return None
            return np.array(row, dtype=np.float64)
        if row.dtype.kind != "O" or row.ndim != 1:
            return None
        row = row.tolist()
    if not isinstance(row, (list, tuple)) or len(row) != n:
        return None
    for t in set(map(type, row)):
        if t is bool or t is np.bool_:
            return None
        if not (t is int or t is float or t is type(None)
                or issubclass(t, (np.integer, np.floating))):
            return None
    arr = np.array(row, dtype=np.float64)
    bad = np.flatnonzero(np.isnan(arr))
    for j in bad:
        if row[j] is None:
            arr[j] = np.inf
        else:
            return None  # a genuine NaN is not an allowed marker
    return arr


def _parse_matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind in "iuf":
        a = np.array(x, dtype=np.float64)
        if a.shape != (n, n) or np.any(np.isnan(a)):
            return None
        return a
    if isinstance(x, np.ndarray) and x.dtype.kind != "O":
        return None
    if not isinstance(x, (list, tuple, np.ndarray)) or len(x) != n:
        return None
    a = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(x):
        r = _row_to_float(row, n)
        if r is None:
            return None
        a[i] = r
    return a


def _check(problem, solution):
    shape = tuple(int(s) for s in problem["shape"])
    if len(shape) != 2 or shape[0] != shape[1]:
        return False
    n = shape[0]
    G = scipy.sparse.csr_matrix(
        (np.asarray(problem["data"], dtype=np.float64),
         np.asarray(problem["indices"]),
         np.asarray(problem["indptr"])),
        shape=shape,
    )
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = _parse_matrix(solution["distance_matrix"], n)
    if D is None:
        return False
    if n == 0:
        return True
    if np.any(np.isnan(D)) or np.any(D == -np.inf):
        return False
    ref = scipy.sparse.csgraph.shortest_path(G, method="D", directed=False)
    ref_inf = np.isinf(ref)
    sol_inf = np.isinf(D)
    if not np.array_equal(ref_inf, sol_inf):
        return False
    fin = ~ref_inf
    diff = np.abs(D[fin] - ref[fin])
    tol = 1e-9 * np.maximum(1.0, np.abs(ref[fin]))
    return bool(np.all(diff <= tol))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
