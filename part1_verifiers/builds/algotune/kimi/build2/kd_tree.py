import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not 1 <= k <= len(points):
            return False
        raw_indices = solution["indices"]
        raw_distances = np.asarray(solution["distances"], dtype=float)
        if not isinstance(raw_indices, (list, tuple, np.ndarray)):
            return False
        if len(raw_indices) != len(queries) or raw_distances.shape != (len(queries), k):
            return False
        if not np.all(np.isfinite(raw_distances)) or np.any(raw_distances < 0):
            return False
        euclidean_rows = []
        for row in raw_indices:
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != k:
                return False
        indices = np.asarray(raw_indices)
        if indices.shape != (len(queries), k):
            return False
        for index in indices.flat:
            if isinstance(index, (bool, np.bool_)) or float(index) != int(index):
                return False
        indices = indices.astype(int)
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        for row in indices:
            if len(set(row.tolist())) != k:
                return False
        expected_distances = cKDTree(points).query(queries, k=k, workers=1)[0]
        if k == 1:
            expected_distances = expected_distances[:, None]
        for i, query in enumerate(queries):
            selected_distances = np.linalg.norm(points[indices[i]] - query, axis=1)
            euclidean_rows.append(selected_distances)
            if np.any(np.diff(selected_distances) < -1e-8):
                return False
            if not np.allclose(selected_distances, expected_distances[i], rtol=1e-5, atol=1e-8):
                return False
        euclidean = np.asarray(euclidean_rows)
        ordinary = np.allclose(raw_distances, euclidean, rtol=1e-4, atol=1e-5)
        squared = np.allclose(raw_distances, euclidean**2, rtol=1e-5, atol=1e-5)
        return ordinary or squared
    except BaseException:
        return False
