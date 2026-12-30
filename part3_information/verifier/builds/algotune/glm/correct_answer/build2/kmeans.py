import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution):
    try:
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        labels_float = np.asarray(solution, dtype=float)
        if labels_float.shape != (x.shape[0],) or not np.all(np.isfinite(labels_float)):
            return False
        if not np.allclose(labels_float, np.round(labels_float), atol=1e-8, rtol=1e-8):
            return False
        labels = np.rint(labels_float).astype(int)
        if labels.shape != (x.shape[0],) or k < 1:
            return False
        if labels.min() < 0 or labels.max() >= k:
            return False
        if len(np.unique(labels)) != k:
            return False
        candidate_centroids = np.array([x[labels == index].mean(axis=0) for index in range(k)])
        candidate_cost = np.sum(np.min(np.sum((x[:, None, :] - candidate_centroids[None, :, :]) ** 2, axis=2), axis=1))
        reference = KMeans(n_clusters=k, n_init=10, random_state=0).fit(x)
        reference_cost = float(reference.inertia_)
        return candidate_cost <= reference_cost + 1e-6 * max(1.0, abs(reference_cost))
    except Exception:
        return False

