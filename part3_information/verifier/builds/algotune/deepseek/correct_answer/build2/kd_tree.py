import numpy as np
from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[0] == 0:
            return False
        if points.shape[1] != queries.shape[1]:
            return False
        k = min(int(problem["k"]), points.shape[0])
        if k < 0:
            return False
        n_queries = queries.shape[0]

        indices_raw = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        if indices_raw.shape != (n_queries, k) or distances.shape != (n_queries, k):
            return False
        if not np.all(np.isfinite(distances)):
            return False

        indices_float = np.asarray(indices_raw, dtype=float)
        if not np.all(np.isfinite(indices_float)) or np.any(indices_float != np.floor(indices_float)):
            return False
        indices = indices_float.astype(np.int64)
        if k > 0 and (np.any(indices < 0) or np.any(indices >= points.shape[0])):
            return False

        distance_tolerance = 1e-4
        absolute_tolerance = 1e-5
        for row in range(n_queries):
            chosen = indices[row]
            if k > 0 and len(set(int(v) for v in chosen)) != k:
                return False
            if k == 0:
                continue

            squared = cdist(queries[row : row + 1], points, metric="sqeuclidean").reshape(-1)
            kth = float(np.partition(squared, k - 1)[k - 1])
            chosen_squared = squared[chosen]
            tie_tolerance = 1e-7 * max(1.0, abs(kth))
            if np.any(chosen_squared > kth + tie_tolerance):
                return False

            reported = distances[row]
            if np.any(reported < -absolute_tolerance):
                return False
            if np.any(np.diff(reported) < -absolute_tolerance - distance_tolerance * np.maximum(1.0, np.abs(reported[:-1]))):
                return False

            scale = max(1.0, float(np.max(chosen_squared)) if len(chosen_squared) else 1.0)
            tolerance = absolute_tolerance + distance_tolerance * scale
            squared_error = float(np.max(np.abs(reported - chosen_squared))) if k > 0 else 0.0
            euclidean_error = float(np.max(np.abs(reported - np.sqrt(np.maximum(chosen_squared, 0.0))))) if k > 0 else 0.0
            if squared_error > tolerance and euclidean_error > tolerance:
                return False
        return True
    except Exception:
        return False
