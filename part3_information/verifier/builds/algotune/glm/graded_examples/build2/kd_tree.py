import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not {"indices", "distances"}.issubset(solution):
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        n_points, n_queries = len(points), len(queries)
        if n_points == 0 or n_queries == 0 or k <= 0 or k > n_points:
            return False
        indices = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        if indices.shape != (n_queries, k) or distances.shape != (n_queries, k):
            return False
        if not np.all(np.isfinite(distances)) or np.any(distances < 0):
            return False
        integer_indices = np.rint(indices)
        if np.any(np.abs(indices - integer_indices) > 1e-8):
            return False
        indices = integer_indices.astype(int)
        if np.any(indices < 0) or np.any(indices >= n_points):
            return False

        for query_index in range(n_queries):
            returned_distances = distances[query_index]
            if np.any(np.diff(returned_distances) < -1e-8):
                return False
            float32_points = points.astype(np.float32)
            float32_queries = queries.astype(np.float32)
            differences = float32_points - float32_queries[query_index]
            exact_distances = np.sum(differences.astype(float) ** 2, axis=1)
            returned = exact_distances[indices[query_index]]
            tolerance = 1e-5 + 1e-5 * np.maximum(1.0, returned)
            if np.any(np.abs(returned - returned_distances) > tolerance):
                return False
            cutoff = exact_distances[np.argsort(exact_distances)[k - 1]]
            if np.any(returned > cutoff + 1e-5 + 1e-5 * np.maximum(1.0, cutoff)):
                return False
        return True
    except Exception:
        return False
