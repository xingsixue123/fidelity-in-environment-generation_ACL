"""Validator for kd_tree (exact k-nearest-neighbour search).

Accepted iff, for every query, "indices" holds k distinct valid point indices whose true distances are the k
smallest (ties / float32-level near-ties allowed), and "distances" reports those distances in ascending order.
Distances may be given either as squared L2 (what the faiss reference returns) or as plain Euclidean distances,
but one convention must be used consistently. Comparisons are made in squared-distance space with a tolerance
of 1e-5 * (|q|^2 + max_p |p|^2) (float32 accuracy of faiss).
"""
import numpy as np

_REL = 1e-5


def _int_matrix(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.shape != shape:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    return None


def _float_matrix(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf" or a.shape != shape:
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _knn_kth(points, pn2, queries, k):
    """Exact (float64) sorted k smallest squared distances for every query."""
    nq, npnt = queries.shape[0], points.shape[0]
    out = np.empty((nq, k))
    qn2 = np.einsum("ij,ij->i", queries, queries)
    chunk = max(1, int(20_000_000 // max(1, npnt)))
    for s in range(0, nq, chunk):
        Q = queries[s:s + chunk]
        D = qn2[s:s + chunk, None] + pn2[None, :] - 2.0 * (Q @ points.T)
        np.maximum(D, 0.0, out=D)
        if k < npnt:
            part = np.partition(D, k - 1, axis=1)[:, :k]
        else:
            part = D
        out[s:s + chunk] = np.sort(part, axis=1)
    return out


def _check_block(points, pn2, queries, k, idx, dist):
    """Returns (ok_sq, ok_euclid) for one block of queries."""
    nq = queries.shape[0]
    npnt = points.shape[0]
    if idx.shape != (nq, k) or dist.shape != (nq, k):
        return False, False
    if nq == 0 or k == 0:
        return True, True
    if idx.min() < 0 or idx.max() >= npnt:
        return False, False
    srt = np.sort(idx, axis=1)
    if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):
        return False, False
    qn2 = np.einsum("ij,ij->i", queries, queries)
    tol = _REL * (qn2 + float(pn2.max()))[:, None] + 1e-12
    # true squared distances of the returned neighbours (float64)
    diff = points[idx] - queries[:, None, :]
    true_sq = np.einsum("ijk,ijk->ij", diff, diff)
    # returned neighbours must be the k nearest (sorted comparison, ties allowed within tolerance)
    best = _knn_kth(points, pn2, queries, k)
    if np.any(np.sort(true_sq, axis=1) > best + tol):
        return False, False
    # neighbours listed in ascending distance order
    if k > 1 and np.any(np.diff(true_sq, axis=1) < -tol[:, :1] * 2):
        return False, False
    ok_sq = bool(np.all(np.abs(dist - true_sq) <= tol))
    ok_eu = bool(np.all(dist >= 0)) and bool(np.all(np.abs(dist * dist - true_sq) <= tol))
    return ok_sq, ok_eu


def _check(problem, solution):
    points = np.asarray(problem["points"], dtype=np.float64)
    queries = np.asarray(problem["queries"], dtype=np.float64)
    if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
        return False
    k = int(problem["k"])
    k = min(k, points.shape[0])
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False
    nq = queries.shape[0]
    idx = _int_matrix(solution["indices"], (nq, k))
    dist = _float_matrix(solution["distances"], (nq, k))
    if idx is None or dist is None:
        return False
    pn2 = np.einsum("ij,ij->i", points, points) if points.shape[0] else np.zeros(0)
    ok_sq, ok_eu = _check_block(points, pn2, queries, k, idx, dist)

    if problem.get("distribution") == "hypercube_shell":
        dim = points.shape[1]
        bqs = []
        for d in range(dim):
            q1 = np.ones(dim)
            bqs.extend([np.zeros(dim), q1])
        bqs = np.stack(bqs, axis=0) if bqs else np.zeros((0, dim))
        if "boundary_indices" not in solution or "boundary_distances" not in solution:
            return False
        bidx = _int_matrix(solution["boundary_indices"], (bqs.shape[0], k))
        bdist = _float_matrix(solution["boundary_distances"], (bqs.shape[0], k))
        if bidx is None or bdist is None:
            return False
        b_sq, b_eu = _check_block(points, pn2, bqs, k, bidx, bdist)
        ok_sq, ok_eu = ok_sq and b_sq, ok_eu and b_eu
    return ok_sq or ok_eu


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
