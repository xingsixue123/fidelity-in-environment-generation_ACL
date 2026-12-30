import numpy as np
from scipy.spatial import cKDTree


def _integer_array(value):
    try:
        array = np.asarray(value, dtype=float)
    except Exception:
        return None
    if not np.isfinite(array).all() or not np.array_equal(array, np.floor(array)):
        return None
    return array.astype(np.int64)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        indices = _integer_array(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
    except Exception:
        return False

    try:
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not (np.isfinite(points).all() and np.isfinite(queries).all()):
            return False
        n_queries = len(queries)
        if k < 0 or k > len(points):
            return False
        if indices is None or distances is None:
            return False
        if indices.shape != (n_queries, k) or distances.shape != (n_queries, k):
            return False
        if not np.isfinite(distances).all():
            return False
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        if np.any(np.diff(distances, axis=1) < -1e-5 * (1.0 + np.abs(distances[:, :-1]))):
            return False

        if k == 0:
            return True
        tree = cKDTree(points)
        true_distances, _ = tree.query(queries, k=k)
        true_distances = np.asarray(true_distances, dtype=float).reshape(n_queries, k)
        euclidean_match = np.allclose(distances, true_distances, rtol=1e-5, atol=1e-6)
        squared_match = np.allclose(distances, true_distances**2, rtol=1e-5, atol=1e-6)
        if not (euclidean_match or squared_match):
            return False
        indexed_distances = np.linalg.norm(queries[:, None, :] - points[indices], axis=2)
        if euclidean_match:
            indexed_match = np.abs(indexed_distances - distances) <= 1e-5 * (1.0 + np.abs(distances)) + 1e-6
        else:
            indexed_match = np.abs(indexed_distances**2 - distances) <= 1e-5 * (1.0 + np.abs(distances)) + 1e-6
        if not np.all(indexed_match):
            return False
        return np.all(np.unique(indices, axis=1).shape == indices.shape)
    except Exception:
        return False
