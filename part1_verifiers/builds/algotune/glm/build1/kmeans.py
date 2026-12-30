import numpy as np

from _validator_utils import finite_array, integer_vector


def is_solution(problem, solution) -> bool:
    try:
        data = finite_array(problem["X"])
        k = int(problem["k"])
        if data is None or data.ndim != 2 or k <= 0 or k > data.shape[0]:
            return False
        labels = integer_vector(solution, data.shape[0])
        if labels is None or np.any(labels < 0) or np.any(labels >= k):
            return False
        if np.unique(labels).size != k:
            return False
        centroids = np.vstack([data[labels == cluster].mean(axis=0) for cluster in range(k)])
        distances = ((data[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2)
        closest = distances.min(axis=1)
        assigned_distance = distances[np.arange(data.shape[0]), labels]
        return bool(np.all(assigned_distance <= closest + 1e-7 * np.maximum(1.0, closest)))
    except Exception:
        return False

