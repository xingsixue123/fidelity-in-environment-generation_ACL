"""Validator for kmeans: labels (length n, integers in [0, k), exactly k clusters used) of a good k-means clustering.

Quality is the within-cluster sum of squares with each cluster represented by its mean.  k-means is non-convex: a
single sklearn k-means++ run is within ~6% of the best known cost on most instances but occasionally (small k with
well separated clusters) converges to a local optimum that is 1.3x - 2.2x worse.  Accepted are labellings that
  (a) are approximately a Lloyd fixed point (one more assignment step to the cluster means may lower the cost by at
      most 2%), and
  (b) either cost <= 1.15 * (best of 4 deterministic sklearn restarts), or are fully converged k-means local optima
      (reassignment improves the cost by < 0.1%) with cost <= 1.6 * that best-of-4 cost.
This rejects random labels, merged/split clusters and unconverged few-iteration Lloyd, and accepts honest runs of
Lloyd / sklearn / MiniBatchKMeans.
"""
import warnings
import numpy as np


def _cost_and_means(X, lab, k):
    n, d = X.shape
    counts = np.bincount(lab, minlength=k).astype(np.float64)
    sums = np.zeros((k, d))
    np.add.at(sums, lab, X)
    nz = counts > 0
    means = np.zeros((k, d))
    means[nz] = sums[nz] / counts[nz][:, None]
    c = float(np.sum((X - means[lab]) ** 2))
    return c, means, counts


def is_solution(problem, solution) -> bool:
    try:
        from sklearn.cluster import KMeans
        X = np.asarray(problem['X'], dtype=np.float64)
        k = int(problem['k'])
        if X.ndim != 2 or k < 1 or not np.all(np.isfinite(X)):
            return False
        n, d = X.shape
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        lab = np.asarray(solution)
        if lab.shape != (n,) or lab.dtype.kind not in 'iuf':
            return False
        if lab.dtype.kind == 'f':
            if not np.all(np.isfinite(lab)) or np.any(lab != np.round(lab)):
                return False
        lab = lab.astype(np.int64)
        if n == 0:
            return True
        if lab.min() < 0 or lab.max() >= k:
            return False
        n_distinct_pts = len(np.unique(X, axis=0))
        if len(np.unique(lab)) != min(k, n_distinct_pts):
            return False
        cost, means, _ = _cost_and_means(X, lab, k)
        # reference: best of 4 deterministic k-means++ restarts
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            km = KMeans(n_clusters=min(k, n_distinct_pts), n_init=4, random_state=0).fit(X)
        ref_cost, _, _ = _cost_and_means(X, km.labels_.astype(np.int64), min(k, n_distinct_pts))
        scale = float(np.sum((X - X.mean(axis=0)) ** 2))
        if cost > 1.6 * ref_cost + 1e-9 * scale:
            return False
        # approximate local optimality (nearest-mean assignment)
        d2 = (np.sum(X * X, axis=1)[:, None] + np.sum(means * means, axis=1)[None, :] - 2.0 * X @ means.T)
        cnt = np.bincount(lab, minlength=k)
        d2[:, cnt == 0] = np.inf
        new = np.argmin(d2, axis=1)
        cost2, _, _ = _cost_and_means(X, new, k)
        improvement = cost - cost2
        if improvement > 0.02 * cost + 1e-9 * scale:
            return False
        if cost <= 1.15 * ref_cost + 1e-9 * scale:
            return True
        return bool(improvement <= 1e-3 * cost + 1e-9 * scale)
    except Exception:
        return False
