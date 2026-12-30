import numpy as np


def _float(value):
    try:
        result = np.asarray(value, dtype=np.float32)
        return result if np.all(np.isfinite(result)) else None
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        points = _float(problem["points"])
        queries = _float(problem["queries"])
        k = int(problem["k"])
        if points is None or queries is None or points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1] or k <= 0:
            return False
        if not isinstance(solution, dict):
            return False
        indices = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        effective_k = min(k, len(points))
        if indices.shape != (len(queries), effective_k) or distances.shape != (len(queries), effective_k):
            return False
        if not np.issubdtype(indices.dtype, np.integer) or not np.all(np.isfinite(distances)) or np.any(distances < -1e-4):
            return False
        differences = points[None, :, :] - queries[:, None, :]
        squared = np.sum(differences * differences, axis=2)
        reference = np.sort(squared, axis=1)[:, :effective_k]
        for query_index in range(len(queries)):
            reported = distances[query_index]
            point_indices = indices[query_index].astype(int)
            if np.any(point_indices < 0) or np.any(point_indices >= len(points)):
                return False
            actual = squared[query_index, point_indices]
            if np.any(np.abs(actual - reported) > 1e-3 * (1.0 + reported)):
                return False
            tolerance = 1e-3 * (1.0 + np.max(reported))
            if np.any(np.diff(reported) < -tolerance):
                return False
            if effective_k > 1 and np.max(np.abs(np.diff(reported))) < 1e-6 * (1.0 + np.max(reported)):
                return False
            if np.any(reported > reference[query_index] + 1e-3 * (1.0 + reference[query_index])):
                return False
        return True
    except Exception:
        return False
