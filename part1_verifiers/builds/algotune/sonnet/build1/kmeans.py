"""Validator for kmeans: labels of a k-means clustering.

Accepted iff
  * labels: 1-d list/array of N integers in [0, k) and every one of the k clusters is non-empty,
  * Lloyd-stable: with the centroids equal to the cluster means, re-assigning every point to its nearest centroid
    can lower the within-cluster sum of squares by at most 1e-4 (relative) -> rejects unconverged / approximate
    clusterings (random labels, k-means++ seeding without iterations, 1-2 Lloyd iterations, mini-batch k-means),
  * quality: the within-cluster sum of squares is at most 1.25 times the best cost found by sklearn KMeans runs
    (fixed seeds; best of 3 runs for small instances, 1 run for large ones). k-means is NP-hard, any good local
    optimum of the kind returned by a single sklearn run (the reference) is accepted; the factor 1.25 covers the
    observed spread of such local optima (up to ~1.2 in bad cases)."""
import warnings
import numpy as np


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['X'], dtype=np.float64)
        k = int(problem['k'])
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        N = X.shape[0]
        if k < 1 or k > N:
            return False
        if isinstance(solution, dict) or solution is None:
            return False
        lab = np.asarray(solution)
        if lab.ndim != 1 or lab.shape[0] != N or lab.dtype.kind not in 'iu':
            return False
        lab = lab.astype(np.int64)
        if lab.min() < 0 or lab.max() >= k:
            return False
        counts = np.bincount(lab, minlength=k)
        if np.any(counts == 0):
            return False
        # centroids = cluster means; cost of the labelling
        cent = np.zeros((k, X.shape[1]))
        np.add.at(cent, lab, X)
        cent /= counts[:, None]
        cost = float(np.sum((X - cent[lab]) ** 2))
        # Lloyd stability
        d2 = (np.sum(X * X, axis=1)[:, None] + np.sum(cent * cent, axis=1)[None, :] - 2.0 * (X @ cent.T))
        nearest = np.maximum(d2.min(axis=1), 0.0)
        # exact distance of each point to its own centroid is known; use it to avoid cancellation noise
        own = np.sum((X - cent[lab]) ** 2, axis=1)
        best_assign = np.minimum(own, nearest)
        gain = float(np.sum(own - best_assign))
        noise = 1e-12 * float(np.sum(X * X) + 1.0)
        if gain > 1e-4 * cost + noise:
            return False
        # quality relative to sklearn's k-means
        from sklearn.cluster import KMeans
        runs = 3 if N * k <= 20000 else 1
        best = np.inf
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            for r in range(runs):
                km = KMeans(n_clusters=k, n_init=1, random_state=r).fit(X)
                best = min(best, float(km.inertia_))
        return bool(cost <= 1.25 * best + 1e-12 * (1.0 + float(np.sum(X * X))))
    except Exception:
        return False
