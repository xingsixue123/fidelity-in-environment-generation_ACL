import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem['X'], dtype=float)
        labels = np.asarray(solution)
        k = int(problem['k'])
        if labels.shape != (len(x),):
            return False
        if labels.dtype.kind not in 'iu':
            if labels.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in labels.flat):
                return False
            labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != k:
            return False
        centroids = np.array([x[labels == j].mean(axis=0) for j in range(k)])
        distances = np.sum((x[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        assigned = distances[np.arange(len(x)), labels]
        if np.any(assigned > distances.min(axis=1) + 1e-7):
            return False
        cost = assigned.sum()
        baseline = KMeans(n_clusters=k, n_init=1, random_state=42).fit(x).inertia_
        return bool(cost <= 1.10 * baseline + 1e-7)
    except BaseException:
        return False
