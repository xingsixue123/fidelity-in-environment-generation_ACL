"""Validator for kmeans.

solution = list/array of N integer cluster labels in [0, k).  k-means is non-convex, so "correct" means "a
k-means clustering of the quality sklearn's KMeans produces", judged by the within-cluster sum of squares with the
cluster means as centroids (the label permutation is irrelevant):
  * labels: length N, integers in [0, k), all k clusters non-empty (an optimal k-means never has an empty cluster);
  * let B be the best cost found by sklearn KMeans (k-means++, 4 restarts, fixed seed).  Accepted iff
      cost <= 1.40 * B and the labelling is a converged Lloyd fixed point (every point is assigned to its nearest
      cluster mean, up to a relative cost change of 1e-6) -- i.e. a genuine, possibly unlucky, local optimum
      as produced by sklearn's own (single, randomly seeded) run, which is ~2% (up to ~25% on the smallest
      instances) above the best-of-many value on average; or
      cost <= 1.03 * B (a labelling of essentially best quality, e.g. from another algorithm, need not be an exact
      Lloyd fixed point).
  Random labels, constant labels, seeding-only / barely iterated clusterings are rejected.
"""
import numpy as np


def _labels(sol, N, k):
    a = np.asarray(sol)
    if a.ndim != 1 or a.shape[0] != N:
        raise ValueError("bad shape")
    if a.dtype.kind in "iu":
        a = a.astype(np.int64)
    elif a.dtype.kind == "f":
        r = np.rint(a)
        if not np.all(np.isfinite(a)) or np.any(r != a):
            raise ValueError("non integral")
        a = r.astype(np.int64)
    else:
        raise ValueError("bad dtype")
    if a.min() < 0 or a.max() >= k:
        raise ValueError("out of range")
    return a


def _centroids(X, lab, k):
    cnt = np.bincount(lab, minlength=k).astype(float)
    C = np.empty((k, X.shape[1]))
    for j in range(X.shape[1]):
        C[:, j] = np.bincount(lab, weights=X[:, j], minlength=k)
    return C / np.maximum(cnt, 1)[:, None], cnt


def _cost(X, lab, k):
    C, cnt = _centroids(X, lab, k)
    return float(((X - C[lab]) ** 2).sum()), C, cnt


def _is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False
        N = X.shape[0]
        lab = _labels(solution, N, k)
        cost, C, cnt = _cost(X, lab, k)
        if np.any(cnt == 0) and N >= k:
            return False
        from sklearn.cluster import KMeans
        km = KMeans(n_clusters=k, n_init=4, random_state=0, algorithm="lloyd").fit(X)
        base, _, _ = _cost(X, km.labels_.astype(np.int64), k)
        base = min(base, float(km.inertia_))
        eps = 1e-12 * max(base, 1e-300)
        if cost <= 1.03 * base + eps:
            return True
        if cost <= 1.40 * base + eps:
            d2 = (X ** 2).sum(1)[:, None] - 2.0 * X @ C.T + (C ** 2).sum(1)[None, :]
            lab2 = np.argmin(d2, axis=1)
            cost2, _, _ = _cost(X, lab2, k)
            if cost - cost2 <= 1e-6 * cost:
                return True
        return False
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
