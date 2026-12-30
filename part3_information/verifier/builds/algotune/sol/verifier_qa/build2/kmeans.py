import numpy as np
from sklearn.cluster import KMeans


def _cost(X, labels):
    return sum(np.sum((X[labels==j] - X[labels==j].mean(axis=0))**2) for j in np.unique(labels))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        labels = np.asarray(solution)
        if labels.shape != (len(X),) or not np.issubdtype(labels.dtype, np.integer) or np.any(labels < 0) or np.any(labels >= k):
            return False
        try:
            ref = KMeans(n_clusters=k).fit(X).labels_
        except Exception:
            ref = np.zeros(len(X), dtype=int)
        return 0.95 * _cost(X, labels) <= _cost(X, ref) + 1e-5
    except Exception:
        return False
