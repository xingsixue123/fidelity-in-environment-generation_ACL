"""Validator for shortest_path_dijkstra (all-pairs shortest paths on an undirected CSR graph).

solution = {'distance_matrix': n x n}. Entries: numbers; unreachable pairs as None or +inf (either accepted).
Accepted iff the matrix is n x n, has no NaN / -inf / negative entries, the reachable/unreachable pattern matches
the true one exactly, and finite entries equal the true shortest-path distances (scipy csgraph Dijkstra with
directed=False, as in the reference) within 1e-9 relative / 1e-9 absolute.
"""
import numpy as np


def _to_float_matrix(dm):
    if isinstance(dm, np.ndarray) and dm.dtype.kind in "fiu":
        return dm.astype(float)
    if isinstance(dm, (str, bytes, dict)) or dm is None:
        raise ValueError
    rows = [list(r) if not isinstance(r, np.ndarray) else r.tolist() for r in dm]
    n = len(rows)
    if any(len(r) != n for r in rows):
        raise ValueError
    a = np.empty((n, n), dtype=object)
    for i, r in enumerate(rows):
        a[i, :] = r
    none_mask = np.equal(a, None)
    a[none_mask] = np.inf
    if any(isinstance(v, (bool, np.bool_, str, bytes)) for v in a.ravel()):
        raise ValueError
    return a.astype(float)


def is_solution(problem, solution):
    try:
        import scipy.sparse
        import scipy.sparse.csgraph

        shape = tuple(int(v) for v in problem["shape"])
        n = shape[0]
        if shape[0] != shape[1]:
            return False
        G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(csgraph=G, method="D", directed=False)
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        D = _to_float_matrix(solution["distance_matrix"])
        if D.shape != (n, n) or np.any(np.isnan(D)) or np.any(np.isneginf(D)):
            return False
        if np.any(np.isposinf(D) != np.isposinf(ref)):
            return False
        fin = np.isfinite(ref)
        return bool(np.all(np.abs(D[fin] - ref[fin]) <= 1e-9 * np.abs(ref[fin]) + 1e-9))
    except Exception:
        return False
