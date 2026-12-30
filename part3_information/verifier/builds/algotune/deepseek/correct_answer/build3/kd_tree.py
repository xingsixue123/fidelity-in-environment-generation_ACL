import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        pts = np.asarray(problem['points'], dtype=float)
        qs = np.asarray(problem['queries'], dtype=float)
        if pts.ndim != 2 or qs.ndim != 2 or pts.shape[1] != qs.shape[1]:
            return False
        if not (np.all(np.isfinite(pts)) and np.all(np.isfinite(qs))):
            return False
        N = pts.shape[0]
        Q = qs.shape[0]
        k = int(problem['k'])
        k = min(k, N)
        if k <= 0 or Q == 0:
            return False
        idx_raw = np.asarray(solution['indices'])
        dist_raw = np.asarray(solution['distances'], dtype=float)
        if idx_raw.shape != (Q, k) or dist_raw.shape != (Q, k):
            return False
        if not np.all(np.isfinite(dist_raw)):
            return False
        if np.any(dist_raw < -1e-6):
            return False
        if idx_raw.dtype == bool or not np.all(np.isfinite(idx_raw.astype(float))):
            return False
        idx = idx_raw.astype(np.int64)
        if np.max(np.abs(idx_raw.astype(float) - idx)) > 1e-9:
            return False
        if np.any(idx < 0) or np.any(idx >= N):
            return False
        if not np.all(np.array([len(set(row.tolist())) for row in idx]) == k):
            return False

        # Exact k-th nearest distance per query (fast tree query).
        tree = cKDTree(pts)
        ref_d, _ = tree.query(qs, k=k, workers=1)
        ref_d = np.asarray(ref_d, dtype=float).reshape(Q, k)
        ref_d2 = ref_d * ref_d

        for qi in range(Q):
            row = idx[qi]
            d2_sel = np.sum((pts[row] - qs[qi]) ** 2, axis=1)
            kth = float(ref_d2[qi, -1]) if k > 0 else 0.0
            neighbor_tol = 1e-4 * (1.0 + abs(kth))
            if np.any(d2_sel > kth + neighbor_tol):
                return False
            provided = dist_raw[qi]
            for j in range(1, k):
                if provided[j] < provided[j - 1] - 1e-5 * (1.0 + abs(provided[j - 1])):
                    return False
            for j in range(k):
                d2j = max(float(d2_sel[j]), 0.0)
                eucl = float(np.sqrt(d2j))
                tol2 = 1e-4 * (1.0 + abs(d2j))
                tole = 1e-4 * (1.0 + abs(eucl))
                if abs(provided[j] - d2j) > tol2 and abs(provided[j] - eucl) > tole:
                    return False
        return True
    except Exception:
        return False
