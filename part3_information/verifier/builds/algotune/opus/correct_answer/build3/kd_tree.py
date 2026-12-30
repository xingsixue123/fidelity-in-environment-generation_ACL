"""Validator for the kd_tree task (exact k-nearest-neighbour search).

For every query the k returned indices must be distinct valid point indices that are a
true set of k nearest neighbours (ties may be broken arbitrarily), listed in ascending
order of distance.  The k-th nearest distance is computed by brute force; because the
reference implementation (faiss IndexFlatL2) works in float32, distances within a small
relative tolerance (5e-6 of |q|^2 + max|p|^2) are treated as ties.
"distances" must match the true distances of the returned indices; both conventions are
accepted: Euclidean distances (as the description says) or squared Euclidean distances
(what the faiss-based reference actually returns).  The convention must be consistent
over the whole answer.
If the problem uses the 'hypercube_shell' distribution, the extra boundary_indices /
boundary_distances outputs of the reference are validated the same way.
"""
import numpy as np

try:
    import faiss
except Exception:  # pragma: no cover
    faiss = None


def _int_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.shape != shape:
        return None
    if a0.size == 0:
        return np.zeros(shape, dtype=np.int64)
    if a0.dtype.kind in "iu":
        return a0.astype(np.int64)
    if a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        return a0.astype(np.int64)
    return None


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.shape != shape:
        return None
    if a0.size == 0:
        return np.zeros(shape, dtype=np.float64)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _kth_smallest_sqdist(P, Q, k):
    """k-th smallest squared distance per query.

    A float32 search (faiss IndexFlatL2, or a numpy GEMM fallback) screens candidates;
    the 2k best candidates are then re-evaluated
    exactly in float64 and the k-th smallest of those is returned.  This is an upper
    bound on the true k-th distance and equals it unless float32 rounding moves a true
    neighbour out of the top 2k (practically impossible), so the validator itself adds
    no float32 error.
    """
    nq = Q.shape[0]
    n = P.shape[0]
    out = np.empty(nq, dtype=np.float64)
    m = min(n, 2 * k)
    if faiss is not None and m < n:
        try:
            index = faiss.IndexFlatL2(P.shape[1])
            index.add(np.ascontiguousarray(P, dtype=np.float32))
            _, cand = index.search(np.ascontiguousarray(Q, dtype=np.float32), m)
            if cand.shape == (nq, m) and np.all(cand >= 0):
                diff = P[cand] - Q[:, None, :] if nq * m * P.shape[1] <= 20_000_000 else None
                if diff is not None:
                    ex = np.einsum("ijk,ijk->ij", diff, diff)
                    return np.partition(ex, k - 1, axis=1)[:, k - 1]
                for s in range(0, nq, 1024):
                    diff = P[cand[s:s + 1024]] - Q[s:s + 1024, None, :]
                    ex = np.einsum("ijk,ijk->ij", diff, diff)
                    out[s:s + 1024] = np.partition(ex, k - 1, axis=1)[:, k - 1]
                return out
        except Exception:
            pass
    P32 = P.astype(np.float32)
    p2 = np.einsum("ij,ij->i", P32, P32)
    block = max(1, int(2_000_000 // max(n, 1)))
    for s in range(0, nq, block):
        q64 = Q[s:s + block]
        q = q64.astype(np.float32)
        q2 = np.einsum("ij,ij->i", q, q)
        D = q2[:, None] + p2[None, :]
        D -= 2.0 * (q @ P32.T)
        if m < n:
            cand = np.argpartition(D, m - 1, axis=1)[:, :m]
        else:
            cand = np.broadcast_to(np.arange(n), (q.shape[0], n))
        diff = P[cand] - q64[:, None, :]
        ex = np.einsum("ijk,ijk->ij", diff, diff)
        out[s:s + block] = np.partition(ex, k - 1, axis=1)[:, k - 1]
    return out


def _check_knn(P, Q, k, idx_raw, dist_raw):
    nq = Q.shape[0]
    n = P.shape[0]
    idx = _int_matrix(idx_raw, (nq, k))
    dist = _real_matrix(dist_raw, (nq, k))
    if idx is None or dist is None:
        return False
    if nq == 0 or k == 0:
        return True
    if np.any(idx < 0) or np.any(idx >= n):
        return False
    if k > 1:
        srt = np.sort(idx, axis=1)
        if np.any(srt[:, 1:] == srt[:, :-1]):
            return False

    # exact squared distances of the returned neighbours
    r = np.empty((nq, k), dtype=np.float64)
    blk = max(1, int(4_000_000 // max(1, k * P.shape[1])))
    for s in range(0, nq, blk):
        diff = P[idx[s:s + blk]] - Q[s:s + blk, None, :]
        r[s:s + blk] = np.einsum("ijk,ijk->ij", diff, diff)

    q2 = np.einsum("ij,ij->i", Q, Q)
    pmax = float(np.max(np.einsum("ij,ij->i", P, P)))
    tol = 5e-6 * (q2 + pmax) + 1e-12  # per query, squared-distance units
    tol2 = tol[:, None]

    # ascending order of (true) distance
    if k > 1 and np.any(r[:, 1:] < r[:, :-1] - tol2):
        return False

    # the returned set is a set of k nearest neighbours
    kth = _kth_smallest_sqdist(P, Q, k)
    if np.any(r.max(axis=1) > kth + tol):
        return False

    # reported distances: squared or plain Euclidean, consistently
    ok_sq = np.all(np.abs(dist - r) <= tol2 + 1e-6 * r)
    if not ok_sq:
        ok_eu = np.all(dist >= 0) and np.all(np.abs(dist * dist - r) <= tol2 + 1e-6 * r)
        if not ok_eu:
            return False
    return True


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    k = min(int(problem["k"]), P.shape[0])
    if not isinstance(solution, dict):
        return False
    if "indices" not in solution or "distances" not in solution:
        return False
    if not _check_knn(P, Q, k, solution["indices"], solution["distances"]):
        return False
    if problem.get("distribution") == "hypercube_shell":
        if "boundary_indices" not in solution or "boundary_distances" not in solution:
            return False
        dim = P.shape[1]
        bqs = []
        for d in range(dim):
            q0 = np.zeros(dim)
            q1 = np.ones(dim)
            bqs.extend([q0, q1])
        bqs = np.stack(bqs, axis=0)
        if not _check_knn(P, bqs, k, solution["boundary_indices"], solution["boundary_distances"]):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
