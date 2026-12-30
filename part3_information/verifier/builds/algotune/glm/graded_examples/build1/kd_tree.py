import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        indices = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        k = int(problem["k"])
        k = min(k, len(points))
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if indices.shape != (len(queries), k) or distances.shape != (len(queries), k):
            return False
        if indices.dtype.kind not in "iu":
            return False
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        if np.any(np.diff(distances, axis=1) < -1e-7):
            return False
        for query_index, query in enumerate(queries):
            row_indices = indices[query_index]
            if np.unique(row_indices).size != k:
                return False
            diffs = points[row_indices] - query
            squared = np.sum(diffs * diffs, axis=1)
            if np.max(np.abs(squared - distances[query_index])) > 1e-4 * max(1, float(np.max(squared))):
                return False
            exact = np.sum((points - query)**2, axis=1)
            if distances[query_index, -1] > np.sort(exact)[k - 1] + 1e-4 * max(1, float(distances[query_index, -1])):
                return False
        return True
    except Exception:
        return False
