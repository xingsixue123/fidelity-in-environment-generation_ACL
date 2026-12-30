import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        n, d = X.shape
        labels = np.asarray(solution)
        if labels.shape != (n,) or not np.issubdtype(labels.dtype, np.integer):
            return False
        if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
            return False
        counts = np.bincount(labels, minlength=k)
        means = np.zeros((k, d), dtype=float)
        np.add.at(means, labels, X)
        means /= counts[:, None]
        distances = np.sum(X * X, axis=1)[:, None] - 2 * X @ means.T + np.sum(means * means, axis=1)[None, :]
        assigned = distances[np.arange(n), labels]
        if np.max(assigned - np.min(distances, axis=1)) > 1e-5 * max(1.0, np.max(abs(distances))):
            return False
        cost = np.sum((X - means[labels]) ** 2)
        baseline = KMeans(n_clusters=k, n_init=1, random_state=42).fit(X).inertia_
        return bool(cost <= 1.05 * baseline + 1e-8)
    except Exception:
        return False
