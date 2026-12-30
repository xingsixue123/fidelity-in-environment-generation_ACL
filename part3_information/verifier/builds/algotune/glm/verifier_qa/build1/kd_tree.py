import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        k = min(k, len(points))
        indices = np.asarray(solution.get("indices"))
        if indices.dtype.kind not in "iu":
            return False
        distances = np.asarray(solution.get("distances"), dtype=float)
        if indices.shape != (len(queries), k) or distances.shape != (len(queries), k):
            return False
        for query_index, query in enumerate(queries):
            row_indices = indices[query_index]
            if np.any(row_indices != np.asarray(row_indices, dtype=int)) or len(set(row_indices.tolist())) != k:
                return False
            if any(int(index) < 0 or int(index) >= len(points) for index in row_indices):
                return False
            row_distances = distances[query_index]
            if not np.isfinite(row_distances).all() or np.any(row_distances < -1e-8) or np.any(np.diff(row_distances) < -1e-5):
                return False
            exact = np.sort(np.sum((points - query) ** 2, axis=1))[:k]
            if not np.allclose(row_distances, exact, rtol=1e-4, atol=1e-4):
                return False
            for index, distance in zip(row_indices, row_distances):
                actual = np.sum((points[int(index)] - query) ** 2)
                if abs(distance - actual) > 1e-4 + 1e-4 * abs(actual):
                    return False
        return True
    except Exception:
        return False
