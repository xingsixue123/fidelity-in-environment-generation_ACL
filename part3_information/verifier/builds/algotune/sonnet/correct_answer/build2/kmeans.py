import numpy as np


def _cost(X, labels, k):
    """Within-cluster sum of squares when each cluster uses its mean as centroid."""
    n, d = X.shape
    cnt = np.bincount(labels, minlength=k).astype(np.float64)
    sums = np.zeros((k, d))
    np.add.at(sums, labels, X)
    nz = cnt > 0
    cent = np.zeros((k, d))
    cent[nz] = sums[nz] / cnt[nz, None]
    diff = X - cent[labels]
    return float(np.sum(diff * diff))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        k = int(problem["k"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False
        n = X.shape[0]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        lab = np.asarray(solution)
        if lab.shape != (n,) or lab.dtype.kind not in "iu":
            if lab.dtype.kind == "f" and lab.shape == (n,) and np.all(np.isfinite(lab)) and np.all(lab == np.round(lab)):
                lab = lab.astype(np.int64)
            else:
                return False
        lab = lab.astype(np.int64)
        if n == 0 or lab.min() < 0 or lab.max() >= k:
            return False
        # all k clusters must be used (when the data has at least k distinct points)
        used = len(np.unique(lab))
        if used < min(k, n):
            n_distinct = len(np.unique(X, axis=0))
            if used < min(k, n_distinct):
                return False
        c_sol = _cost(X, lab, k)
        # Reference quality: several k-means++ runs of sklearn (fixed seeds => deterministic); the number of
        # runs adapts to the instance size to keep the check cheap.
        from sklearn.cluster import KMeans
        runs = int(min(20, max(4, 1_000_000 // max(1, n * k))))
        costs = []
        for r in range(runs):
            km = KMeans(n_clusters=k, n_init=1, random_state=r).fit(X)
            costs.append(_cost(X, km.labels_.astype(np.int64), k))
        c_best, c_worst = min(costs), max(costs)
        # k-means is non-convex, so any good local optimum is accepted: within 10% of the best cost found
        # by the reference runs, widened to 1.2x the spread of the local optima that single sklearn runs
        # reach on this very instance (capped at 35%).  Random / sorted assignments are >= 40% worse.
        spread = c_worst / max(c_best, 1e-300) - 1.0
        tau = min(0.35, max(0.10, 1.2 * spread))
        return bool(c_sol <= c_best * (1.0 + tau) + 1e-9)
    except Exception:
        return False
