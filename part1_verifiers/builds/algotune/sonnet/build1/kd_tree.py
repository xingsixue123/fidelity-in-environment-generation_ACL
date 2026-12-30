"""Validator for kd_tree (k nearest neighbours of every query point).

indices: n_queries x k distinct valid point indices per row; distances: n_queries x k, ascending per row.
Each returned neighbour set must be a valid set of k nearest neighbours and the reported distances must be the
distances to the returned neighbours.
Float32 round-off: the reference (faiss IndexFlatL2, float32) is exact up to ~4e-7 * (|q|^2 + |p|^2) in squared
distance; neighbours whose squared distance exceeds the k-th smallest one by less than 3e-6 * (|q|^2 + |p|^2) are
treated as ties (interchangeable), reported distances may deviate by the same amount.
The description asks for Euclidean distances, but the reference actually returns SQUARED Euclidean distances (faiss
IndexFlatL2); both conventions are accepted, as long as the whole output uses one of them."""
import numpy as np

REL = 3e-6


def _num_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        raise ValueError('non numeric')
    return a.astype(np.float64)


def is_solution(problem, solution):
    try:
        P = np.asarray(problem['points'], dtype=np.float64)
        Q = np.asarray(problem['queries'], dtype=np.float64)
        k = int(problem['k'])
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        N = P.shape[0]
        nq = Q.shape[0]
        k = min(k, N)
        if k < 1:
            return False
        if not isinstance(solution, dict) or 'indices' not in solution or 'distances' not in solution:
            return False
        idx = np.asarray(solution['indices'])
        if idx.shape != (nq, k) or idx.dtype.kind not in 'iu':
            return False
        idx = idx.astype(np.int64)
        dist = _num_array(solution['distances'])
        if dist.shape != (nq, k) or not np.all(np.isfinite(dist)) or np.any(dist < 0):
            return False
        if idx.min() < 0 or idx.max() >= N:
            return False
        if k > 1:
            s = np.sort(idx, axis=1)
            if np.any(s[:, 1:] == s[:, :-1]):
                return False
        ok_euclid = True
        ok_sq = True
        pn = np.sum(P * P, axis=1)
        qn = np.sum(Q * Q, axis=1)
        chunk = max(1, int(1e7 // max(N, 1)))
        for a in range(0, nq, chunk):
            q = Q[a:a + chunk]
            ii = idx[a:a + chunk]
            dd = dist[a:a + chunk]
            d2 = qn[a:a + chunk, None] + pn[None, :] - 2.0 * (q @ P.T)      # approximate float64 squared distances
            np.maximum(d2, 0.0, out=d2)
            diff = P[ii] - q[:, None, :]
            t2 = np.einsum('qkd,qkd->qk', diff, diff)                        # exact squared distances of the answer
            norm = qn[a:a + chunk, None] + pn[ii] + 1e-300
            # k-th smallest exact squared distance: take the k+margin candidates and refine them exactly
            kk = min(N, k + 8)
            cand = np.argpartition(d2, kk - 1, axis=1)[:, :kk] if kk < N else np.tile(np.arange(N), (len(q), 1))
            dc = P[cand] - q[:, None, :]
            c2 = np.einsum('qkd,qkd->qk', dc, dc)
            kth2 = np.partition(c2, k - 1, axis=1)[:, k - 1]
            tol = REL * norm
            # every returned point must be among the k nearest (up to ties / float32 round-off)
            if np.any(t2 > kth2[:, None] + tol):
                return False
            if ok_euclid:   # distances are Euclidean: compare squares
                sq = dd * dd
                if np.any(np.abs(sq - t2) > tol) or (k > 1 and np.any(np.diff(sq, axis=1) < -tol[:, 1:])):
                    ok_euclid = False
            if ok_sq:       # distances are squared Euclidean
                if np.any(np.abs(dd - t2) > tol) or (k > 1 and np.any(np.diff(dd, axis=1) < -tol[:, 1:])):
                    ok_sq = False
            if not (ok_euclid or ok_sq):
                return False
        return bool(ok_euclid or ok_sq)
    except Exception:
        return False
