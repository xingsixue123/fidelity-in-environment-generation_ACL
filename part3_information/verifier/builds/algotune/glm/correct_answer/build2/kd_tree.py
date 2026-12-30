import numpy as np


def is_solution(problem, solution):
    try:
        points = np.asarray(problem["points"], dtype=np.float64)
        queries = np.asarray(problem["queries"], dtype=np.float64)
        k = int(problem["k"])
        indices = np.asarray(solution["indices"], dtype=int)
        distances = np.asarray(solution["distances"], dtype=np.float64)
        if points.ndim != 2 or queries.ndim != 2 or k <= 0:
            return False
        if indices.shape != distances.shape or indices.shape != (queries.shape[0], min(k, len(points))):
            return False
        if indices.min() < 0 or indices.max() >= len(points):
            return False
        actual = ((points[indices] - queries[:, None, :]) ** 2).sum(axis=2)
        if not np.allclose(actual, distances, atol=1e-5, rtol=1e-5):
            return False
        if np.any(np.diff(distances, axis=1) < -1e-6):
            return False
        return True
    except Exception:
        return False

