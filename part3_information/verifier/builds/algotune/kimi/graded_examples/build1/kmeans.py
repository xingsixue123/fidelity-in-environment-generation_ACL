import numpy as np
import sklearn.cluster


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if data.ndim != 2 or not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != len(data):
            return False
        labels = np.asarray(solution)
        if labels.ndim != 1 or labels.size != len(data):
            return False
        if labels.dtype.kind not in "iu":
            if labels.dtype.kind != "f" or not np.all(np.isfinite(labels)) or not np.all(labels == np.floor(labels)):
                return False
        labels = labels.astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k) or np.unique(labels).size != k:
            return False
        centroids = np.zeros((k, data.shape[1]), dtype=float)
        for cluster in range(k):
            centroids[cluster] = np.mean(data[labels == cluster], axis=0)
        inertia = float(np.sum((data - centroids[labels]) ** 2))
        reference_model = sklearn.cluster.KMeans(n_clusters=k, n_init=10, random_state=42)
        reference_labels = reference_model.fit_predict(data)
        reference_centroids = reference_model.cluster_centers_
        reference_inertia = float(np.sum((data - reference_centroids[reference_labels]) ** 2))
        return bool(inertia <= reference_inertia + 0.1 * max(1.0, reference_inertia))
    except Exception:
        return False
