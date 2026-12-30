import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        labels = np.asarray(solution)
        if labels.shape != (len(X),) or labels.dtype.kind not in 'iu' or np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != k:
            return False
        centers = np.array([X[labels == j].mean(axis=0) for j in range(k)])
        sq = np.sum((X[:, None, :] - centers[None, :, :])**2, axis=2)
        assigned = sq[np.arange(len(X)), labels]
        if np.any(assigned - np.min(sq, axis=1) > 1e-5 * np.maximum(1, assigned)):
            return False
        cost = assigned.sum()
        ref = KMeans(n_clusters=k, n_init=3, random_state=42).fit(X)
        slack = 1.25 if k <= 4 else 1.15
        return bool(cost <= ref.inertia_ * slack + 1e-6)
    except Exception:
        return False
