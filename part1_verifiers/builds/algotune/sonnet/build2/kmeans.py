"""Validator for kmeans.

labels: one integer in [0, k) per sample.  The k-means cost of the labelling (sum of squared distances of every point to
the mean of its cluster) must be within 8% of the best cost found by the validator's own k-means (k-means++, 3 starts).
The reference solver is sklearn KMeans with a random seed (one start), whose own cost varies by a few percent between
runs, so a sharper threshold would reject the reference; random / constant labellings cost 50%-300% more; genuinely bad local optima (merged clusters, +15%..+40%) are rejected.
"""
import numpy as np

_REL_TOL = 0.08


def _int_labels(x, n, k):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.ndim != 1 or a.shape[0] != n or a.dtype == object or a.dtype.kind in "USVcb":
        raise ValueError
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            raise ValueError
    elif a.dtype.kind not in "iu":
        raise ValueError
    a = a.astype(np.int64)
    if n and (a.min() < 0 or a.max() >= k):
        raise ValueError
    return a


def _cost(X, lab, k):
    cnt = np.bincount(lab, minlength=k).astype(float)
    S = np.zeros((k, X.shape[1]))
    np.add.at(S, lab, X)
    nz = cnt > 0
    mu = np.zeros_like(S)
    mu[nz] = S[nz] / cnt[nz, None]
    diff = X - mu[lab]
    return float(np.einsum("ij,ij->", diff, diff))


def _check(problem, solution):
    from sklearn.cluster import KMeans

    X = np.asarray(problem["X"], dtype=float)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1 or not np.all(np.isfinite(X)):
        return False
    n = X.shape[0]
    lab = _int_labels(solution, n, k)
    c = _cost(X, lab, k)
    if not np.isfinite(c):
        return False
    if k >= n:
        # every point can be its own cluster: the optimum is 0
        return c <= 1e-9 * max(1.0, float(np.sum((X - X.mean(axis=0)) ** 2)))
    km = KMeans(n_clusters=k, n_init=3, init="k-means++", random_state=0).fit(X)
    best = min(float(km.inertia_), _cost(X, km.labels_.astype(np.int64), k))
    return c <= best * (1.0 + _REL_TOL) + 1e-9 * max(1.0, best)


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
