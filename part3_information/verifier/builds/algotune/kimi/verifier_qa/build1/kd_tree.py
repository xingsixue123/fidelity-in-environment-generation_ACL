import numpy as np
from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "indices" not in solution or "distances" not in solution:
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        raw_indices = solution["indices"]
        raw_distances = solution["distances"]
        if type(raw_indices) is not np.ndarray and not isinstance(raw_indices, (list, tuple)):
            return False
        if type(raw_distances) is not np.ndarray and not isinstance(raw_distances, (list, tuple)):
            return False
        if len(raw_indices) != len(queries):
            return False
        indices = np.empty((len(queries), k), dtype=int)
        for row in range(len(queries)):
            if len(raw_indices[row]) != k:
                return False
            for column, value in enumerate(raw_indices[row]):
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                    return False
                indices[row, column] = int(value)
        distances = np.asarray(raw_distances, dtype=float)
        if distances.shape != (len(queries), k) or not np.all(np.isfinite(distances)):
            return False
        if np.any(distances < 0.0) or np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        for row in indices:
            if len(set(row.tolist())) != k:
                return False
        if np.any(np.diff(distances, axis=1) < -1e-5):
            return False
        exact_distances, _ = cKDTree(points).query(queries, k=k, workers=1)
        if k == 1:
            exact_distances = exact_distances[:, None]
        exact_squared = np.asarray(exact_distances, dtype=float) ** 2
        returned_squared = np.empty_like(distances)
        for row, query in enumerate(queries):
            delta = points[indices[row]] - query
            returned_squared[row] = np.sum(delta * delta, axis=1)
        if not np.allclose(distances, returned_squared, rtol=1e-4, atol=1e-4):
            return False
        return bool(np.allclose(distances, exact_squared, rtol=1e-4, atol=1e-4))
    except Exception:
        return False
