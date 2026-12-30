import numpy as np
from sklearn.cluster import KMeans as SKKMeans


def _inertia(X, labels):
    total = 0.0
    for lab in np.unique(labels):
        idx = np.where(labels == lab)[0]
        if idx.size:
            diff = X[idx] - X[idx].mean(axis=0)
            total += float(np.sum(diff * diff))
    return total


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        if X.ndim != 2 or X.shape[0] == 0 or k < 1:
            return False
        N = X.shape[0]
        raw = np.asarray(solution)
        if raw.ndim != 1 or raw.size != N:
            return False
        try:
            vals = raw.astype(float)
        except Exception:
            return False
        if not np.all(np.isfinite(vals)) or not np.allclose(vals, np.round(vals), atol=1e-9):
            return False
        labels = np.round(vals).astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != min(k, N):
            return False

        cand = _inertia(X, labels)
        if k >= N:
            return cand <= 1e-9
        base_labels = SKKMeans(n_clusters=k, n_init=1, random_state=0).fit(X).labels_
        base = _inertia(X, base_labels)
        return cand <= base * 1.02 + 1e-9
    except Exception:
        return False
