"""Validator for the kmeans task.

k-means is NP-hard and the reference (sklearn KMeans, one random k-means++ start, unseeded) itself returns
different local optima from run to run - on small instances independent runs differ in cost by up to ~2x.
So a labelling is accepted iff it is a converged k-means (Lloyd) solution of reasonable quality:
  * one integer label per sample, each in [0, k), and all k clusters non-empty (when n_samples >= k);
  * the labels are the mapping induced by their own centroids (centroid = mean of its cluster), i.e. the cost
    sum_i ||x_i - mu_{l_i}||^2 equals the description's cost sum_i min_j ||x_i - mu_j||^2 up to 1e-6 relative.
    sklearn's outputs satisfy this exactly; random labels, seeding-only or partially converged (mini-batch,
    few-iteration) solutions do not;
  * sanity bound: cost <= 4 x the cost of a fixed-seed sklearn KMeans run (rejects degenerate fixed points).
"""
import numbers

import numpy as np
from sklearn.cluster import KMeans

_FIXED_POINT_RTOL = 1e-6
_QUALITY_FACTOR = 4.0


def _as_labels(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        out = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
            out.append(int(e))
        return np.array(out, dtype=np.int64)
    return None


def _centroids(X, labels, k):
    C = np.zeros((k, X.shape[1]))
    cnt = np.bincount(labels, minlength=k).astype(np.float64)
    np.add.at(C, labels, X)
    nonempty = cnt > 0
    C[nonempty] /= cnt[nonempty][:, None]
    return C, nonempty


def _cost(X, labels, k):
    C, _ = _centroids(X, labels, k)
    return float(np.sum((X - C[labels]) ** 2))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1:
        return False
    n = X.shape[0]
    labels = _as_labels(solution, n)
    if labels is None:
        return False
    if n == 0:
        return True
    if np.any(labels < 0) or np.any(labels >= k):
        return False
    C, nonempty = _centroids(X, labels, k)
    if n >= k and not np.all(nonempty):
        return False

    # fixed point of Lloyd's algorithm: no point is (non-negligibly) closer to another centroid
    own = np.sum((X - C[labels]) ** 2, axis=1)
    best = np.full(n, np.inf)
    xx = np.einsum("ij,ij->i", X, X)
    step = max(1, 4_000_000 // max(1, k))
    Cn = C[nonempty]
    cc = np.einsum("ij,ij->i", Cn, Cn)
    for s in range(0, n, step):
        d2 = xx[s:s + step, None] + cc[None, :] - 2.0 * (X[s:s + step] @ Cn.T)
        best[s:s + step] = np.maximum(np.min(d2, axis=1), 0.0)
    cost = float(np.sum(own))
    induced = float(np.sum(np.minimum(best, own)))
    scale = max(cost, 1e-300)
    if cost - induced > _FIXED_POINT_RTOL * scale + 1e-12 * float(np.sum(xx)):
        return False

    # sanity bound on quality
    if n > k:
        ref = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X).labels_
        ref_cost = _cost(X, np.asarray(ref, dtype=np.int64), k)
        if cost > _QUALITY_FACTOR * ref_cost + 1e-12:
            return False
    return True
