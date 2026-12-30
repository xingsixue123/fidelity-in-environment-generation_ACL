import numpy as np


def _distance_array(x, n):
    """Matrix with None / inf for unreachable pairs -> float64 array (inf for None); None if malformed."""
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x, dtype=object) if not isinstance(x, np.ndarray) else x
    if a.dtype == object:
        if a.shape != (n, n):
            return None
        none_mask = np.vectorize(lambda v: v is None, otypes=[bool])(a)
        b = np.where(none_mask, np.inf, 0.0).astype(np.float64)
        rest = ~none_mask
        vals = a[rest]
        for v in vals.ravel().tolist():
            if isinstance(v, (str, bytes, bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
                return None
        b[rest] = np.array(vals.tolist(), dtype=np.float64)
        a = b
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if a.shape != (n, n) or np.any(np.isnan(a)):
        return None
    if np.any(a == -np.inf):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        import scipy.sparse
        from scipy.sparse.csgraph import shortest_path
        shape = tuple(int(s) for s in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        n = shape[0]
        G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        D = _distance_array(solution["distance_matrix"], n)
        if D is None:
            return False
        ref = shortest_path(G, method="D", directed=False)
        inf_ref = np.isinf(ref)
        inf_sol = np.isinf(D)
        if not np.array_equal(inf_ref, inf_sol):
            return False
        fin = ~inf_ref
        if not np.allclose(D[fin], ref[fin], rtol=1e-9, atol=1e-9):
            return False
        return True
    except Exception:
        return False
