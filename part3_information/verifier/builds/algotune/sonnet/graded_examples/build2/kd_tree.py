import numpy as np


def _int_matrix(x, shape):
    a = np.asarray(x)
    if a.dtype.kind in "iu":
        pass
    elif a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            raise ValueError("non-integral indices")
    else:
        raise ValueError("bad index dtype")
    if a.shape != shape:
        raise ValueError("bad shape")
    return a.astype(np.int64)


def _float_matrix(x, shape):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        raise ValueError("bad distance dtype")
    a = a.astype(np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError("bad distances")
    return a


def _check_knn(P, Q, k, idx, dist, pn2):
    """idx/dist: (nq,k).  True iff idx are k distinct valid nearest neighbours of each query, sorted by distance,
    and dist are their distances (either squared L2 as faiss reports them, or plain L2)."""
    nq, dim = Q.shape
    N = P.shape[0]
    if idx.shape != (nq, k) or dist.shape != (nq, k):
        return False
    if nq == 0:
        return True
    if idx.min() < 0 or idx.max() >= N:
        return False
    if dist.min() < 0:
        return False
    # distinct neighbours in every row
    srt = np.sort(idx, axis=1)
    if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):
        return False

    pmax = float(pn2.max())
    sq_ok = True    # reported distances are squared L2
    pl_ok = True    # reported distances are plain L2
    chunk = max(1, int(2e7 // max(N, 1)))
    chunk = min(chunk, max(1, int(2e7 // max(k * dim, 1))))
    for s in range(0, nq, chunk):
        e = min(nq, s + chunk)
        q = Q[s:e]
        qn2 = np.sum(q * q, axis=1)
        D2 = qn2[:, None] + pn2[None, :] - 2.0 * (q @ P.T)
        np.maximum(D2, 0.0, out=D2)
        if k >= N:
            tau = D2.max(axis=1)
        else:
            tau = np.partition(D2, k - 1, axis=1)[:, k - 1]
        # absolute error scale of the (float32) reference and of float64 evaluation
        tol = 2e-5 * tau + 5e-6 * (qn2 + pmax) + 1e-12
        # exact squared distances of the returned neighbours
        ii = idx[s:e]
        diff = P[ii] - q[:, None, :]
        d2r = np.sum(diff * diff, axis=2)  # (c,k)
        # every returned point must be at least as close as the k-th nearest point
        if np.any(d2r > (tau + tol)[:, None]):
            return False
        # ordered by distance
        if k > 1 and np.any(d2r[:, 1:] < d2r[:, :-1] - tol[:, None]):
            return False
        r = dist[s:e]
        if sq_ok and np.any(np.abs(r - d2r) > 2 * tol[:, None]):
            sq_ok = False
        if pl_ok and np.any(np.abs(r * r - d2r) > 2 * tol[:, None]):
            pl_ok = False
        if not (sq_ok or pl_ok):
            return False
    return sq_ok or pl_ok


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        P = np.asarray(problem["points"], dtype=np.float64)
        Q = np.asarray(problem["queries"], dtype=np.float64)
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
            return False
        N, dim = P.shape
        nq = Q.shape[0]
        k = int(problem["k"])
        k = min(k, N)
        if k < 1:
            return False
        if "indices" not in solution or "distances" not in solution:
            return False
        pn2 = np.sum(P * P, axis=1)
        idx = _int_matrix(solution["indices"], (nq, k))
        dist = _float_matrix(solution["distances"], (nq, k))
        if not _check_knn(P, Q, k, idx, dist, pn2):
            return False

        if problem.get("distribution") == "hypercube_shell":
            bqs = []
            for d in range(dim):
                q0 = np.zeros(dim)
                q1 = np.ones(dim)
                bqs.extend([q0, q1])
            B = np.stack(bqs, axis=0)
            if "boundary_indices" not in solution or "boundary_distances" not in solution:
                return False
            bidx = _int_matrix(solution["boundary_indices"], (B.shape[0], k))
            bdist = _float_matrix(solution["boundary_distances"], (B.shape[0], k))
            if not _check_knn(P, B, k, bidx, bdist, pn2):
                return False
        return True
    except Exception:
        return False
