"""Validator for kd_tree (k nearest neighbours, Euclidean).

solution = {'indices': (n_queries x k) ints, 'distances': (n_queries x k) floats}. Accepted iff, for every query,
  * the k indices are distinct valid point indices;
  * they are a valid set of k nearest neighbours: every returned point's true (float64) distance is <= the true k-th
    smallest distance * (1 + 1e-5) + 1e-9 (ties / float32 rounding allowed, anything else rejected);
  * the returned order is ascending in true distance (same tolerance) and the reported distances are ascending;
  * the reported distances are the Euclidean distances of the returned points (|D^2 - d^2| <= 1e-4 d^2 + atol).
    The reference (faiss IndexFlatL2) actually returns SQUARED distances although the text says "Euclidean", so a
    solution is also accepted if ALL its distances are consistently the squared distances.
"""
import numpy as np


def _int_array(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind not in "iu":
        raise ValueError
    return a.astype(np.int64)


def _kth_sq_dist(P, Q, Pc, Qc, p2, k):
    """True (float64) k-th smallest squared distance for every query."""
    N, dim = P.shape
    nq = Q.shape[0]
    thr = np.empty(nq)
    step = max(1, int(2e7 // max(N, 1)))
    for s in range(0, nq, step):
        e = min(nq, s + step)
        q = Qc[s:e]
        d2 = (q * q).sum(1)[:, None] + p2[None, :] - 2.0 * (q @ Pc.T)
        thr[s:e] = np.partition(d2, k - 1, axis=1)[:, k - 1] if k < N else d2.max(axis=1)
    return thr


def is_solution(problem, solution):
    try:
        P = np.asarray(problem["points"], dtype=float)
        Q = np.asarray(problem["queries"], dtype=float)
        if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1] or not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
            return False
        N, dim = P.shape
        nq = Q.shape[0]
        k = int(problem["k"])
        k = min(k, N)
        if k < 1 or nq < 1:
            return False
        if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
            return False
        idx = _int_array(solution["indices"])
        D = solution["distances"]
        if isinstance(D, (str, bytes, dict)) or D is None:
            return False
        D = np.asarray(D)
        if D.dtype.kind not in "fiu":
            return False
        D = D.astype(float)
        if idx.shape != (nq, k) or D.shape != (nq, k) or not np.all(np.isfinite(D)):
            return False
        if idx.min() < 0 or idx.max() >= N:
            return False
        srt = np.sort(idx, axis=1)
        if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):
            return False

        mu = P.mean(axis=0)
        Pc = P - mu
        Qc = Q - mu
        p2 = np.einsum("ij,ij->i", Pc, Pc)
        sc = 1.0 + max(float(p2.max()), float(np.einsum("ij,ij->i", Qc, Qc).max()))
        atol = 1e-6 * sc

        thr = _kth_sq_dist(P, Q, Pc, Qc, p2, k)  # true k-th smallest squared distance per query
        diff = P[idx] - Q[:, None, :]
        d2_all = np.einsum("qkd,qkd->qk", diff, diff)
        thr = np.maximum(thr, 0.0)
        # (1+1e-5) on distance == (1+1e-5)^2 on squared distance; small absolute slack for float round-off
        if np.any(d2_all > thr[:, None] * (1 + 1e-5) ** 2 + 1e-12 * sc):
            return False
        d_true = np.sqrt(d2_all)
        if k > 1:
            if np.any(np.diff(d_true, axis=1) < -(1e-5 * d_true[:, 1:] + 1e-9)):
                return False
            if np.any(np.diff(D, axis=1) < -(1e-4 * np.abs(D[:, 1:]) + atol)):
                return False

        ok_euclid = np.all(np.abs(D * D - d2_all) <= 1e-4 * d2_all + atol) and np.all(D >= 0)
        ok_squared = np.all(np.abs(D - d2_all) <= 1e-4 * d2_all + atol) and np.all(D >= 0)
        return bool(ok_euclid or ok_squared)
    except Exception:
        return False
