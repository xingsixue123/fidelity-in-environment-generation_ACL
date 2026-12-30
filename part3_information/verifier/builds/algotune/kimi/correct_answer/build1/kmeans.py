import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        raw = np.asarray(solution)
        if X.ndim != 2 or raw.shape != (len(X),) or k < 1 or k > len(X):
            return False
        if not np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_):
            return False
        labels = raw.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
            return False
        if not np.all(np.isfinite(X)):
            return False
        centroids = np.vstack([X[labels == j].mean(axis=0) for j in range(k)])
        squared = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        chosen = squared[np.arange(len(X)), labels]
        if np.any(chosen > squared.min(axis=1) + 1e-7 * max(1.0, float(chosen.max(initial=0.0)))):
            return False
        inertia = float(chosen.sum())
        reference = KMeans(n_clusters=k, n_init=3, random_state=42).fit(X)
        best = float(reference.inertia_)
        if inertia <= best + 2e-5 * max(1.0, best):
            return True
        local = KMeans(n_clusters=k, n_init=1, init=centroids, max_iter=300,
                       tol=0.0, random_state=42).fit(X)
        return bool(inertia <= float(local.inertia_) + 2e-5 * max(1.0, inertia))
    except Exception:
        return False
