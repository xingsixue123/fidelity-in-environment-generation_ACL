import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        labels = np.asarray(solution, dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or labels.ndim != 1 or labels.shape[0] != len(matrix):
            return False
        if not (np.isfinite(matrix).all() and np.isfinite(labels).all()):
            return False
        if not np.array_equal(labels, np.floor(labels)):
            return False
        labels = labels.astype(int)
        if k <= 0 or k > len(matrix) or np.any(labels < 0) or np.any(labels >= k):
            return False
        if np.unique(labels).size != k:
            return False
        centroids = np.vstack([matrix[labels == cluster].mean(axis=0) for cluster in range(k)])
        objective = float(np.sum((matrix - centroids[labels]) ** 2))
        reference = KMeans(n_clusters=k, n_init=10, random_state=0).fit(matrix)
        tolerance = 1e-7 * (1.0 + abs(reference.inertia_)) + 1e-9
        return objective <= reference.inertia_ + tolerance
    except Exception:
        return False
