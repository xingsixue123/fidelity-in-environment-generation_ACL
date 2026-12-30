import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        labels = np.asarray(solution)
        n = len(data)
        if data.ndim != 2 or k <= 0 or k > n or labels.shape != (n,):
            return False
        if not np.all(np.isfinite(data)):
            return False
        integer_labels = np.rint(labels)
        if np.any(np.abs(labels - integer_labels) > 1e-9):
            return False
        labels = integer_labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
            return False
        centers = np.vstack([data[labels == cluster].mean(axis=0) for cluster in range(k)])
        squared_distances = np.sum((data[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        nearest = np.argmin(squared_distances, axis=1)
        minimum = squared_distances[np.arange(n), nearest]
        if np.any(squared_distances[np.arange(n), labels] > minimum + 1e-7 * (1.0 + minimum)):
            return False
        cost = float(squared_distances[np.arange(n), labels].sum())
        reference = KMeans(n_clusters=k, n_init=1, random_state=0).fit(data)
        reference_cost = float(reference.inertia_)
        if not np.isfinite(cost) or not np.isfinite(reference_cost):
            return False
        return cost <= reference_cost * (1.0 + 5.0) + 1e-8
    except Exception:
        return False
