import numpy as np
from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        raw_indices = solution["indices"]
        indices = np.asarray(raw_indices)
        distances = np.asarray(solution["distances"], dtype=float)
        k = min(int(problem["k"]), len(points))
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if indices.shape != (len(queries), k) or distances.shape != (len(queries), k):
            return False
        if not np.issubdtype(indices.dtype, np.integer) or np.issubdtype(indices.dtype, np.bool_):
            return False
        indices = indices.astype(np.int64, copy=False)
        if np.any(indices < 0) or np.any(indices >= len(points)) or not np.all(np.isfinite(distances)):
            return False
        if any(len(set(row.tolist())) != k for row in indices):
            return False
        if k == 0:
            return bool(np.all(np.isfinite(points)) and np.all(np.isfinite(queries)))
        all_distances = cdist(queries, points, metric="euclidean")
        kth = np.partition(all_distances, k - 1, axis=1)[:, k - 1]
        for row in range(len(queries)):
            chosen = all_distances[row, indices[row]]
            tolerance = 3e-5 * max(1.0, float(kth[row]))
            if np.any(chosen > kth[row] + tolerance) or np.any(np.diff(chosen) < -tolerance):
                return False
        selected = all_distances[np.arange(len(queries))[:, None], indices]
        euclidean = np.allclose(distances, selected, rtol=3e-4, atol=2e-6)
        squared = np.allclose(distances, selected * selected, rtol=3e-4, atol=2e-6)
        return bool(euclidean or squared)
    except Exception:
        return False
