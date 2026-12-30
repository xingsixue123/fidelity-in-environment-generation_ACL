import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if len(points) == 0 or len(queries) == 0 or not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
            return False
        requested_k = problem["k"]
        if isinstance(requested_k, bool) or int(requested_k) != requested_k or requested_k <= 0:
            return False
        k = min(int(requested_k), len(points))
        indices = np.asarray(solution["indices"], dtype=int)
        distances = np.asarray(solution["distances"], dtype=float)
        if indices.shape != (len(queries), k) or distances.shape != (len(queries), k):
            return False
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        if np.any(distances < -1e-5) or not np.all(np.isfinite(distances)):
            return False
        if any(len(set(map(int, row))) != k for row in indices):
            return False
        tree = cKDTree(points)
        expected = tree.query(queries, k=k)[0]
        expected_linear = expected
        expected_squared = expected ** 2
        linear_errors = np.abs(distances - expected_linear) / np.maximum(1.0, np.abs(expected_linear))
        squared_errors = np.abs(distances - expected_squared) / np.maximum(1.0, np.abs(expected_squared))
        linear = np.all(linear_errors <= 2e-3)
        squared = np.all(squared_errors <= 2e-3)
        if not (linear or squared):
            return False
        for row_indices, row_distances, query in zip(indices, distances, queries):
            actual = np.linalg.norm(points[row_indices] - query, axis=1)
            if squared:
                if not np.allclose(actual ** 2, row_distances, rtol=2e-3, atol=2e-3):
                    return False
            else:
                if not np.allclose(actual, row_distances, rtol=2e-3, atol=2e-3):
                    return False
        return True
    except Exception:
        return False
