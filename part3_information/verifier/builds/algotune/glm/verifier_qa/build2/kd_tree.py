import numpy as np
from _validator_common import integer_index


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = problem["k"]
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not isinstance(k, int) or not 1 <= k <= points.shape[0] or queries.shape[0] != problem.get("n_queries", queries.shape[0]):
            return False
        indices = solution.get("indices")
        distances = solution.get("distances")
        if not isinstance(indices, list) or not isinstance(distances, list) or len(indices) != len(distances) or len(indices) != queries.shape[0]:
            return False
        expected = np.sum((points[:, None, :] - queries[None, :, :]) ** 2, axis=2)
        for query_index, (row_indices, row_distances) in enumerate(zip(indices, distances)):
            if not isinstance(row_indices, list) or not isinstance(row_distances, list) or len(row_indices) != len(row_distances) or len(row_indices) != k:
                return False
            converted = []
            seen = set()
            for value in row_indices:
                index = integer_index(value, len(points))
                if index is None or index in seen:
                    return False
                seen.add(index)
                converted.append(index)
            values = np.asarray(row_distances, dtype=float)
            if values.shape != (k,) or not np.all(np.isfinite(values)) or np.any(values < -1e-10) or np.any(np.diff(values) < -1e-5):
                return False
            if not np.allclose(values, expected[converted, query_index], rtol=1e-4, atol=1e-4):
                return False
            if not np.allclose(values, np.sort(expected[:, query_index])[:k], rtol=1e-4, atol=1e-4):
                return False
        return True
    except Exception:
        return False
