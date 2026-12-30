import numbers
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=np.float32)
        queries = np.asarray(problem["queries"], dtype=np.float32)
        k = int(problem["k"])
        raw_indices = solution["indices"]
        raw_distances = solution["distances"]
        if not isinstance(raw_indices, (list, tuple, np.ndarray)) or not isinstance(raw_distances, (list, tuple, np.ndarray)):
            return False
        if len(raw_indices) != len(queries) or len(raw_distances) != len(queries):
            return False
        for row in raw_indices:
            if len(row) != k or any(isinstance(i, (bool, np.bool_)) or not isinstance(i, numbers.Integral) for i in row):
                return False
        indices = np.asarray(raw_indices, dtype=np.int64)
        distances = np.asarray(raw_distances, dtype=float)
        if indices.shape != (len(queries), k) or distances.shape != indices.shape:
            return False
        if np.any(indices < 0) or np.any(indices >= len(points)) or not np.all(np.isfinite(distances)) or np.any(distances < 0):
            return False
        if any(np.unique(row).size != k for row in indices):
            return False
        actual = np.sum((points[indices] - queries[:, None, :]) ** 2, axis=2, dtype=np.float32)
        if not np.allclose(distances, actual, rtol=1e-4, atol=1e-6):
            return False
        if np.any(np.diff(distances, axis=1) < -1e-6 * (1.0 + np.abs(distances[:, :-1]))):
            return False
        block_size = max(1, min(256, 1000000 // max(1, len(points))))
        point_norms = np.sum(points * points, axis=1, dtype=np.float32)
        for start in range(0, len(queries), block_size):
            stop = min(len(queries), start + block_size)
            q = queries[start:stop]
            squared = np.sum(q * q, axis=1, dtype=np.float32)[:, None] + point_norms[None, :] - 2.0 * (q @ points.T)
            np.maximum(squared, 0.0, out=squared)
            kth = np.partition(squared, k - 1, axis=1)[:, k - 1]
            if np.any(distances[start:stop, -1] > kth + 1e-5 * (1.0 + kth)):
                return False
        return True
    except Exception:
        return False
