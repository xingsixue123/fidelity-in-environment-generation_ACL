import numpy as np
from sklearn.cluster import KMeans


def _labels_cost(X, labels, k):
    total = 0.0
    for c in range(k):
        mask = labels == c
        count = int(np.sum(mask))
        if count == 0:
            continue
        mean = np.mean(X[mask], axis=0)
        diff = X[mask] - mean
        total += float(np.sum(diff * diff))
    return total


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        if X.ndim != 2:
            return False
        n = X.shape[0]
        if not np.all(np.isfinite(X)) or k < 1:
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        if len(solution) != n:
            return False

        labels = np.empty(n, dtype=int)
        for i, value in enumerate(solution):
            # Integral floats are NOT accepted for k-means labels.
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
                return False
            lab = int(value)
            if lab < 0 or lab >= k:
                return False
            labels[i] = lab

        cost = _labels_cost(X, labels, k)

        # Fresh, default, unseeded sklearn reference run.
        try:
            model = KMeans(n_clusters=k)
            model.fit(X)
            ref_labels = np.asarray(model.labels_, dtype=int)
            ref_cost = _labels_cost(X, ref_labels, k)
        except Exception:
            # Trivial fallback reference: everything in cluster 0.
            ref_cost = _labels_cost(X, np.zeros(n, dtype=int), 1)

        return 0.95 * cost <= ref_cost + 1e-5
    except Exception:
        return False
