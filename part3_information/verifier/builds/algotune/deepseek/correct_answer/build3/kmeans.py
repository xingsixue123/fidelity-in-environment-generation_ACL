import numpy as np
from sklearn.cluster import KMeans


def _sse(X, labels, k):
    total = 0.0
    for c in range(k):
        pts = X[labels == c]
        if len(pts) == 0:
            continue
        mu = pts.mean(axis=0)
        dif = pts - mu
        total += float(np.sum(dif * dif))
    return total


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        if X.ndim != 2 or X.shape[0] == 0 or k < 1 or not np.all(np.isfinite(X)):
            return False
        labels = np.asarray(solution)
        if labels.ndim != 1 or labels.size != X.shape[0]:
            return False
        if labels.dtype == bool or not np.all(np.isfinite(labels.astype(float))):
            return False
        li = labels.astype(np.int64)
        if np.max(np.abs(labels.astype(float) - li)) > 1e-9:
            return False
        if np.any(li < 0) or np.any(li >= k):
            return False
        # K-means output must use all k clusters.
        if len(set(li.tolist())) != k:
            return False

        # A converged k-means solution is a fixed point of Lloyd's assignment
        # step: every point is at least as close to its own centroid as to any
        # other centroid.  This accepts any local optimum (several can exist)
        # while rejecting arbitrary/degenerate labellings.
        centroids = np.empty((k, X.shape[1]), dtype=float)
        for c in range(k):
            centroids[c] = X[li == c].mean(axis=0)
        dist2 = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        own = dist2[np.arange(X.shape[0]), li]
        best = dist2.min(axis=1)
        tol = 1e-8 * (1.0 + float(np.max(dist2)))
        if np.any(own > best + tol):
            return False

        # Reject wildly bad fixed points; converged local optima are accepted.
        ref = KMeans(n_clusters=k, n_init=3, random_state=0).fit(X)
        ref_sse = float(ref.inertia_)
        sse = _sse(X, li, k)
        return sse <= 3.0 * ref_sse + 1e-6
    except Exception:
        return False
