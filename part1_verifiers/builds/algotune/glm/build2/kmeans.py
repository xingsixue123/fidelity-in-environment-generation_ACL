import numpy as np
from sklearn.cluster import KMeans


def _objective(data, labels, k):
    n = len(data)
    if len(labels) != n or not np.issubdtype(np.asarray(labels).dtype, np.integer):
        return None
    labels = np.asarray(labels, dtype=int)
    if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
        return None
    centers = np.array([data[labels == cluster].mean(axis=0) for cluster in range(k)])
    assigned_squared = np.sum((data - centers[labels]) ** 2, axis=1)
    nearest_squared = np.min(np.sum((data[:, None, :] - centers[None, :, :]) ** 2, axis=2), axis=1)
    if np.max(assigned_squared - nearest_squared) > 1e-5 * (1.0 + np.max(nearest_squared)):
        return None
    return float(np.sum(assigned_squared))


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        labels = np.asarray(solution)
        candidate = _objective(data, labels, k)
        if candidate is None:
            return False
        reference_labels = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(data)
        reference = _objective(data, reference_labels, k)
        return reference is not None and candidate <= reference + 1e-6 * (1.0 + abs(reference))
    except Exception:
        return False
