import numbers

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not all(k in solution for k in ("indices", "distances")):
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1] or k <= 0:
            return False
        index_values = solution["indices"]
        distance_values = solution["distances"]
        if isinstance(index_values, np.ndarray):
            index_values = index_values.tolist()
        if isinstance(distance_values, np.ndarray):
            distance_values = distance_values.tolist()
        if not isinstance(index_values, list) or not isinstance(distance_values, list):
            return False
        if len(index_values) != len(queries) or len(distance_values) != len(queries):
            return False
        for query, index_row_values, distance_row_values in zip(queries, index_values, distance_values):
            if isinstance(index_row_values, np.ndarray):
                index_row_values = index_row_values.tolist()
            if isinstance(distance_row_values, np.ndarray):
                distance_row_values = distance_row_values.tolist()
            if not isinstance(index_row_values, list) or not isinstance(distance_row_values, list):
                return False
            if len(index_row_values) != k or len(distance_row_values) != k:
                return False
            if not all(isinstance(i, (int, np.integer)) and not isinstance(i, bool) for i in index_row_values):
                return False
            if len(set(index_row_values)) != k or any(i < 0 or i >= len(points) for i in index_row_values):
                return False
            distances = np.asarray(distance_row_values, dtype=float)
            if not np.all(np.isfinite(distances)) or np.any(distances < -1e-12):
                return False
            if np.any(np.diff(distances) < -1e-5):
                return False
            exact = np.empty(k, dtype=float)
            for position, index in enumerate(index_row_values):
                difference = points[index] - query
                exact[position] = float(np.dot(difference, difference))
            if not np.allclose(distances, exact, rtol=1e-4, atol=1e-4):
                return False
            all_distances = np.sum((points - query) ** 2, axis=1)
            if not np.allclose(sorted(distances), np.sort(all_distances)[:k], rtol=1e-4, atol=1e-4):
                return False
        return True
    except Exception:
        return False
