import warnings

import numpy as np
import contextlib

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None


def _single_thread():
    """Run dense linear algebra single-threaded (multi-threaded LAPACK can be pathologically slow for small sizes)."""
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()


# Allowed relative excess of the within-cluster sum of squares over a (fixed-seed) scikit-learn KMeans run.
# (k-means has many local optima: independent runs of good algorithms differ by about +-1%.)
_REL_TOL = 0.03


def _wcss(X, labels, k):
    """Within-cluster sum of squares when every cluster's centroid is the mean of its members."""
    cnt = np.bincount(labels, minlength=k).astype(float)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    mu = sums / np.maximum(cnt, 1.0)[:, None]
    diff = X - mu[labels]
    return float(np.sum(diff * diff))


def _reference_cost(X, k):
    from sklearn.cluster import KMeans
    with warnings.catch_warnings(), _single_thread():
        warnings.simplefilter("ignore")
        km = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X)
    return _wcss(X, np.asarray(km.labels_, dtype=np.int64), k)


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or k < 1 or not np.all(np.isfinite(X)):
            return False
        n = X.shape[0]
        if isinstance(solution, (dict, str, bytes)) or solution is None:
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "iu" or a.shape != (n,):
            return False
        lab = a.astype(np.int64)
        if n == 0:
            return True
        if lab.min() < 0 or lab.max() >= k:
            return False

        cost = _wcss(X, lab, k)
        if k >= n:
            # every point can be its own cluster: optimal cost is 0
            return cost <= 1e-9 * max(1.0, float(np.sum(X * X)))
        ref = _reference_cost(X, k)
        return bool(cost <= ref * (1.0 + _REL_TOL) + 1e-9 * max(1.0, float(np.sum(X * X))))
    except Exception:
        return False
