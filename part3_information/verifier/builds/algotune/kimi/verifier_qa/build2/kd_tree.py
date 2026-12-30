import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "indices" not in solution or "distances" not in solution:
            return False
        raw_indices = solution["indices"]
        raw_distances = solution["distances"]
        if not isinstance(raw_indices, (list, tuple)) and type(raw_indices) is not np.ndarray:
            return False
        if not isinstance(raw_distances, (list, tuple)) and type(raw_distances) is not np.ndarray:
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = min(int(problem["k"]), len(points))
        shape = (len(queries), k)
        index_array = np.asarray(raw_indices, dtype=object)
        distance_array = np.asarray(raw_distances)
        if index_array.shape != shape or distance_array.shape != shape or distance_array.dtype.kind not in "biuf":
            return False
        distances = np.asarray(distance_array, dtype=float)
        if not np.all(np.isfinite(distances)) or np.any(distances < 0.0):
            return False
        if np.any(np.diff(distances, axis=1) < -1e-5):
            return False
        indices = np.empty(shape, dtype=int)
        for row in range(shape[0]):
            if len(set(index_array[row].tolist())) != k:
                return False
            for column in range(shape[1]):
                value = index_array[row, column]
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                    return False
                if value < 0 or value >= len(points):
                    return False
                indices[row, column] = int(value)
        returned_distances = np.sum((points[indices] - queries[:, None, :]) ** 2, axis=2)
        if not np.allclose(distances, returned_distances, rtol=1e-4, atol=1e-4):
            return False
        _, expected_indices = cKDTree(points).query(queries, k=k, eps=0.0, workers=1)
        if k == 1:
            expected_indices = expected_indices[:, None]
        expected_distances = np.sum((points[expected_indices] - queries[:, None, :]) ** 2, axis=2)
        order = np.argsort(expected_distances, axis=1, kind="stable")
        expected_distances = np.take_along_axis(expected_distances, order, axis=1)
        return bool(np.allclose(distances, expected_distances, rtol=1e-4, atol=1e-4))
    except Exception:
        return False
