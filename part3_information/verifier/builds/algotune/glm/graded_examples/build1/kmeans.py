import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        labels = np.asarray(solution)
        n = len(X)
        if X.ndim != 2 or labels.shape != (n,) or labels.dtype.kind not in "iu":
            return False
        if np.any(labels < 0) or np.any(labels >= k) or np.unique(labels).size != min(k, n):
            return False
        cost = 0.0
        centers = np.empty((k, X.shape[1]), dtype=float)
        for cluster in range(k):
            members = X[labels == cluster]
            if len(members) == 0:
                return False
            centers[cluster] = members.mean(axis=0)
            cost += float(np.sum((members - centers[cluster])**2))
        n_init = 20 if len(X) <= 1000 else 10
        baseline = KMeans(n_clusters=k, n_init=n_init, random_state=42, algorithm="lloyd").fit(X)
        baseline_cost = float(baseline.inertia_)
        return bool(cost <= baseline_cost + 2e-2 * max(1, baseline_cost))
    except Exception:
        return False
