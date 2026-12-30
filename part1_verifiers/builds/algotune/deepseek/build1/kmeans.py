import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k <= 0 or k > len(X):
            return False
        labels = np.asarray(solution)
        if labels.ndim != 1 or len(labels) != len(X) or np.any(labels != np.round(labels)):
            return False
        labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != k:
            return False

        means = np.empty((k, X.shape[1]), dtype=float)
        for c in range(k):
            means[c] = X[labels == c].mean(axis=0)
        d2 = np.sum((X[:, None, :] - means[None, :, :]) ** 2, axis=2)
        own = d2[np.arange(len(X)), labels]
        best = d2.min(axis=1)
        scale = max(1.0, float(np.max(d2)))
        return np.all(own <= best + 1e-8 * scale)
    except Exception:
        return False
