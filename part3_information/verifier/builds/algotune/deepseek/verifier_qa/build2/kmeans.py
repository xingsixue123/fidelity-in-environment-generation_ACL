"""Validator for the kmeans task."""
import numpy as np
import sklearn.cluster


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _cluster_cost(X, labels):
    cost = 0.0
    for c in np.unique(labels):
        mask = labels == c
        if not np.any(mask):
            continue
        pts = X[mask]
        mean = pts.mean(axis=0)
        cost += float(np.sum((pts - mean) ** 2))
    return cost


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['k'])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False
        n = X.shape[0]
        if not _is_seq(solution):
            return False
        raw = list(solution)
        if len(raw) != n:
            return False
        ints = []
        for v in raw:
            if isinstance(v, (bool, np.bool_)):
                return False
            # Labels must be genuine integers; integral floats are not accepted.
            if not isinstance(v, (int, np.integer)):
                return False
            iv = int(v)
            if iv < 0 or iv >= k:
                return False
            ints.append(iv)
        labels = np.asarray(ints, dtype=np.int64)
        cost_sol = _cluster_cost(X, labels)

        try:
            model = sklearn.cluster.KMeans(n_clusters=k).fit(X)
            ref_labels = np.asarray(model.labels_, dtype=np.int64)
        except Exception:
            # Trivial reference: every point in cluster 0.
            ref_labels = np.zeros(n, dtype=np.int64)
        cost_ref = _cluster_cost(X, ref_labels)
        return 0.95 * cost_sol <= cost_ref + 1e-5
    except Exception:
        return False
