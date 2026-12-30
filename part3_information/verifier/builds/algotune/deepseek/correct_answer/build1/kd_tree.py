import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2:
            return False
        if points.shape[1] != queries.shape[1] or points.shape[0] == 0:
            return False
        if not (np.all(np.isfinite(points)) and np.all(np.isfinite(queries))):
            return False
        nq = queries.shape[0]
        k = int(problem["k"])
        k = min(k, points.shape[0])
        if k <= 0:
            return False
        if not isinstance(solution, dict):
            return False
        ind = np.asarray(solution["indices"])
        dist = np.asarray(solution["distances"], dtype=float)
        if ind.shape != (nq, k) or dist.shape != (nq, k):
            return False
        if not np.all(np.isfinite(dist)):
            return False
        if np.any(np.abs(ind - np.round(ind)) > 1e-9):
            return False
        ind = np.round(ind).astype(int)
        if np.any(ind < 0) or np.any(ind >= points.shape[0]):
            return False
        for row in ind:
            if np.unique(row).size != k:
                return False
        if np.any(np.diff(dist, axis=1) < -1e-7):
            return False
        actual_sq = np.sum((points[ind] - queries[:, None, :]) ** 2, axis=2)
        scale = max(1.0, float(np.max(actual_sq)))
        linear_ok = np.allclose(dist, np.sqrt(actual_sq), rtol=1e-4, atol=1e-5 * scale)
        squared_ok = np.allclose(dist, actual_sq, rtol=1e-4, atol=1e-5 * scale)
        if not (linear_ok or squared_ok):
            return False
        tree = cKDTree(points)
        true_dist, _ = tree.query(queries, k=k)
        true_dist = np.asarray(true_dist, dtype=float).reshape(nq, k)
        true_sq = np.sort(true_dist ** 2, axis=1)
        returned_sq = np.sort(actual_sq, axis=1)
        return np.allclose(returned_sq, true_sq, rtol=1e-4, atol=1e-5 * scale)
    except Exception:
        return False
