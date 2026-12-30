import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        labels_raw = np.asarray(solution)
        clusters = int(problem["k"])
        if data.ndim != 2 or labels_raw.ndim != 1 or len(labels_raw) != len(data):
            return False
        if not np.issubdtype(labels_raw.dtype, np.integer) or labels_raw.dtype == np.dtype(bool):
            return False
        labels = labels_raw.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= clusters) or len(np.unique(labels)) != clusters:
            return False
        centroids = np.empty((clusters, data.shape[1]), dtype=float)
        for cluster in range(clusters):
            centroids[cluster] = data[labels == cluster].mean(axis=0)
        differences = data - centroids[labels]
        objective = float(np.sum(differences * differences))
        reference = KMeans(n_clusters=clusters, n_init=10, random_state=42).fit(data)
        reference_objective = float(reference.inertia_)
        return objective <= 1.10 * reference_objective + 1e-8 * max(1.0, reference_objective)
    except Exception:
        return False
