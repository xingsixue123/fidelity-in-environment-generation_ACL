import numpy as np

from _validator_utils import finite_array, numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("indices", "distances")):
            return False
        points = finite_array(problem["points"])
        queries = finite_array(problem["queries"])
        k = int(problem["k"])
        if points is None or queries is None or points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        n_points = points.shape[0]
        expected_k = min(k, n_points)
        if expected_k <= 0:
            return False
        indices = numeric_array(solution["indices"])
        distances = numeric_array(solution["distances"])
        if indices is None or distances is None:
            return False
        if indices.shape != (queries.shape[0], expected_k) or distances.shape != (queries.shape[0], expected_k):
            return False
        if not np.all(np.isfinite(distances)) or np.any(distances < -1e-8):
            return False
        rounded = np.rint(indices)
        if not np.allclose(indices, rounded, atol=0, rtol=0):
            return False
        indices = rounded.astype(np.int64)
        if np.any(indices < 0) or np.any(indices >= n_points):
            return False
        distance_step_scale = np.maximum(1.0, np.maximum(distances[:, :-1], distances[:, 1:]))
        if np.any(np.diff(distances, axis=1) > 1e-6 * distance_step_scale):
            return False
        squared = ((queries[:, None, :] - points[None, :, :]) ** 2).sum(axis=2)
        sorted_squared = np.sort(squared, axis=1)
        threshold = sorted_squared[:, expected_k - 1][:, None]
        selected_squared = squared[np.arange(queries.shape[0])[:, None], indices]
        distance_scale = np.maximum(1.0, np.maximum(np.abs(selected_squared), np.abs(distances)))
        if np.any(selected_squared > threshold + 1e-6 * distance_scale):
            return False
        squared_mode = np.allclose(distances, selected_squared, atol=1e-5, rtol=1e-5)
        euclidean_mode = np.allclose(distances, np.sqrt(np.maximum(selected_squared, 0.0)), atol=1e-5, rtol=1e-5)
        return bool(squared_mode or euclidean_mode)
    except Exception:
        return False

