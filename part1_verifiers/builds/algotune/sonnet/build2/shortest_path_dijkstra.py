"""Validator for shortest_path_dijkstra.

solution = {"distance_matrix": n x n}.  Unreachable pairs are None (or inf); everything else a finite number.  The matrix must
match scipy.sparse.csgraph.shortest_path(method="D", directed=False) of the CSR graph (the reference definition) exactly in
reachability and within 1e-9 relative / 1e-9 absolute in value (weights are integers, so the true distances are exact).
"""
import numpy as np


def _dist_matrix(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x, dtype=object) if not isinstance(x, np.ndarray) else x
    if a.dtype == object:
        if a.ndim != 2 or a.shape != (n, n):
            raise ValueError
        out = np.empty((n, n), dtype=float)
        for i in range(n):
            for j in range(n):
                v = a[i, j]
                if v is None:
                    out[i, j] = np.inf
                elif isinstance(v, (bool, np.bool_, str, bytes)):
                    raise ValueError
                elif isinstance(v, (int, float, np.integer, np.floating)):
                    out[i, j] = float(v)
                else:
                    raise ValueError
        a = out
    else:
        if a.dtype.kind not in "iuf":
            raise ValueError
        a = a.astype(float)
    if a.shape != (n, n) or np.any(np.isnan(a)) or np.any(a == -np.inf):
        raise ValueError
    return a


def _check(problem, solution):
    import scipy.sparse
    import scipy.sparse.csgraph

    shape = tuple(int(v) for v in problem["shape"])
    if len(shape) != 2 or shape[0] != shape[1]:
        return False
    n = shape[0]
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = _dist_matrix(solution["distance_matrix"], n)
    G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
    T = scipy.sparse.csgraph.shortest_path(csgraph=G, method="D", directed=False)
    if np.any(np.isinf(T) != np.isinf(D)):
        return False
    fin = np.isfinite(T)
    return bool(np.all(np.abs(D[fin] - T[fin]) <= 1e-9 + 1e-9 * np.abs(T[fin])))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
