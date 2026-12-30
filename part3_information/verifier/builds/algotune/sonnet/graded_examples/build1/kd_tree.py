"""Validator for the k-nearest-neighbour (KD-tree) task."""
import numpy as np

# float32-level tolerance (the reference uses faiss in float32); relative to |q|^2 + |p|^2
_REL = 3e-6


def _num_array(v, kinds):
    if v is None or isinstance(v, (str, bytes, dict, set)):
        return None
    a = np.asarray(v)
    if a.dtype.kind not in kinds:
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=np.float64)
        qs = np.asarray(problem["queries"], dtype=np.float64)
        k = int(problem["k"])
        if pts.ndim != 2 or qs.ndim != 2 or pts.shape[1] != qs.shape[1]:
            return False
        if not (np.all(np.isfinite(pts)) and np.all(np.isfinite(qs))):
            return False
        Np, d = pts.shape
        Nq = qs.shape[0]
        k = min(k, Np)
        if k < 1 or Nq < 1:
            return False

        if not hasattr(solution, "keys") or "indices" not in solution or "distances" not in solution:
            return False
        idx = _num_array(solution["indices"], "iu")
        dist = _num_array(solution["distances"], "iuf")
        if idx is None or dist is None or idx.shape != (Nq, k) or dist.shape != (Nq, k):
            return False
        dist = dist.astype(np.float64)
        if not np.all(np.isfinite(dist)):
            return False
        if idx.dtype.kind == "u" and idx.size and idx.max() > np.iinfo(np.int64).max:
            return False
        idx = idx.astype(np.int64)
        if idx.min() < 0 or idx.max() >= Np:
            return False
        # neighbours of one query must be distinct points
        srt = np.sort(idx, axis=1)
        if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):
            return False

        p2 = np.einsum("ij,ij->i", pts, pts)
        q2 = np.einsum("ij,ij->i", qs, qs)

        # exact (float64) squared distance from every query to its claimed neighbours
        true_claim = np.empty((Nq, k))
        chunk = max(1, int(2e7 // max(1, k * d)))
        for s in range(0, Nq, chunk):
            diff = pts[idx[s:s + chunk]] - qs[s:s + chunk, None, :]
            true_claim[s:s + chunk] = np.einsum("qkd,qkd->qk", diff, diff)
        scale_claim = q2[:, None] + p2[idx]
        tol_claim = _REL * scale_claim + 1e-12

        # ---- optimality: the returned set is a k-nearest set (ties / float32 noise tolerated).
        # Sorted claimed true distances sc[0..k-1] are valid iff, for every rank j,
        # at most j points are strictly closer than sc[j] - tol  (<=> j-th true NN distance >= sc[j] - tol).
        sc = np.sort(true_claim, axis=1)
        tol_q = _REL * (q2 + p2[idx].max(axis=1)) + 1e-12
        thr = sc - tol_q[:, None]                       # (Nq, k)
        chunk = max(1, int(4e6 // max(1, Np)))
        for s in range(0, Nq, chunk):
            e = min(Nq, s + chunk)
            D2 = q2[s:e, None] + p2[None, :] - 2.0 * (qs[s:e] @ pts.T)
            mask = D2 < thr[s:e, k - 1:k]               # strictly closer than the k-th claimed
            cnt = mask.sum(axis=1)
            if np.any(cnt > k - 1):
                return False
            rows, cols = np.nonzero(mask)
            if rows.size:
                vals = D2[rows, cols]
                for j in range(k - 1):
                    c = np.bincount(rows[vals < thr[s:e][rows, j]], minlength=e - s)
                    if np.any(c > j):
                        return False
        # ---- listed in ascending order of distance
        if k > 1 and np.any(np.diff(true_claim, axis=1) < -np.maximum(tol_claim[:, 1:], tol_claim[:, :-1])):
            return False

        # ---- reported distances belong to the returned neighbours.
        # Accept squared L2 (what the reference / faiss returns) or plain Euclidean distances,
        # but consistently for the whole answer.
        if np.all(dist >= -tol_claim) and np.all(np.abs(dist - true_claim) <= tol_claim):
            return True
        if np.all(dist >= 0):
            sq = dist * dist
            if np.all(np.abs(sq - true_claim) <= tol_claim):
                return True
        return False
    except Exception:
        return False
