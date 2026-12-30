import numpy as np
from scipy.spatial.distance import cdist
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        count = int(problem["k"])
        labels = np.asarray(solution)
        if data.ndim != 2 or labels.shape != (data.shape[0],) or labels.dtype.kind not in "iu":
            return False
        labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= count) or len(np.unique(labels)) != count:
            return False
        centroids = np.stack([data[labels == cluster].mean(axis=0) for cluster in range(count)])
        squared_distances = cdist(data, centroids, metric="sqeuclidean")
        assigned_distances = squared_distances[np.arange(len(data)), labels]
        nearest_distances = np.min(squared_distances, axis=1)
        if np.any(assigned_distances > nearest_distances + 2e-8 * np.maximum(1.0, nearest_distances)):
            return False
        candidate_cost = float(np.sum(assigned_distances))
        model = KMeans(n_clusters=count, n_init=10, random_state=42)
        reference_labels = model.fit_predict(data)
        reference_cost = float(np.sum((data - model.cluster_centers_[reference_labels]) ** 2))
        return bool(candidate_cost <= 1.2 * reference_cost + 2e-8 * max(1.0, reference_cost))
    except Exception:
        return False
