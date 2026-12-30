import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem['points'], dtype=float)
        Q = np.asarray(problem['queries'], dtype=float)
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
            return False
        npoints, dim = P.shape
        nq = Q.shape[0]
        k = int(problem['k'])
        k = min(k, npoints)
        if k < 1:
            return False
        if not isinstance(solution, dict) or 'indices' not in solution or 'distances' not in solution:
            return False
        idx_raw = np.asarray(solution['indices'])
        D = np.asarray(solution['distances'], dtype=float)
        if idx_raw.shape != (nq, k) or D.shape != (nq, k):
            return False
        if not np.all(np.isfinite(D)) or np.any(D < -1e-9):
            return False
        if not np.allclose(D, np.round(D), rtol=0.0, atol=1e-12):
            # distances need not be integral; this branch is only a cheap NaN guard
            pass

        if not np.all(np.isfinite(idx_raw)):
            return False
        idx = np.asarray(idx_raw, dtype=float)
        if not np.allclose(idx, np.round(idx), rtol=0.0, atol=1e-9):
            return False
        idx = np.round(idx).astype(np.int64)
        if np.any(idx < 0) or np.any(idx >= npoints):
            return False
        if np.any(D[:, :-1] - D[:, 1:] > 1e-9):
            return False

        # Claimed distances must be the actual squared L2 distances (faiss convention).
        actual = np.sum((P[idx] - Q[:, None, :]) ** 2, axis=2)
        if not np.allclose(D, actual, rtol=1e-4, atol=1e-8):
            return False

        # The returned multiset of distances must be the k nearest distances.
        p2 = np.sum(P * P, axis=1)
        q2 = np.sum(Q * Q, axis=1)
        D2 = q2[:, None] + p2[None, :] - 2.0 * (Q @ P.T)
        np.maximum(D2, 0.0, out=D2)
        kth = np.partition(D2, k - 1, axis=1)[:, :k]
        kth.sort(axis=1)
        return np.allclose(D, kth, rtol=1e-4, atol=1e-8)
    except Exception:
        return False
