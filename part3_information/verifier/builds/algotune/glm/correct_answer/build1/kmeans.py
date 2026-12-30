import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        data = np.asarray(problem["X"], dtype=float)
        k = problem["k"]
        if data.ndim != 2 or len(data) == 0 or not np.all(np.isfinite(data)):
            return False
        if isinstance(k, bool) or int(k) != k or not 1 <= int(k) <= len(data):
            return False
        k = int(k)
        labels = np.asarray(solution)
        if labels.ndim != 1 or len(labels) != len(data):
            return False
        if np.any(labels != np.floor(labels)) or np.any(labels < 0) or np.any(labels >= k):
            return False
        labels = labels.astype(int)
        if len(np.unique(labels)) != k:
            return False
        centroids = np.vstack([data[labels == cluster].mean(axis=0) for cluster in range(k)])
        all_distances = np.linalg.norm(data[:, None, :] - centroids[None, :, :], axis=2)
        if np.any(np.arange(k)[labels] != np.argmin(all_distances, axis=1)):
            return False
        objective = float(np.sum(all_distances[np.arange(len(data)), labels] ** 2))
        reference = KMeans(n_clusters=k, n_init=5, random_state=0).fit(data)
        tolerance = 1e-6 * max(1.0, abs(float(reference.inertia_)))
        return objective <= float(reference.inertia_) + tolerance
    except Exception:
        return False
