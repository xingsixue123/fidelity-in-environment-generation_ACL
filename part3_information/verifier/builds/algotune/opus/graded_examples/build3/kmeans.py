"""Validator for kmeans.

Accepted iff the answer is a sequence of n integer labels in [0, k) whose k-means cost (within-cluster sum of
squares, each cluster measured around its own mean) is at most 1.05 x the cost of a deterministic run of the
reference method (sklearn KMeans(n_clusters=k), k-means++ init, random_state=0). K-means is NP-hard and the reference
is itself a randomised heuristic, so a 5% slack is allowed; garbage / unconverged labelings are rejected.
"""
import numpy as np

_SLACK = 1.05


def _cost(X, lab, k):
    cnt = np.bincount(lab, minlength=k).astype(np.float64)
    S = np.zeros((k, X.shape[1]))
    np.add.at(S, lab, X)
    nz = cnt > 0
    # sum ||x - mean||^2 = sum ||x||^2 - sum_c ||S_c||^2 / n_c  (computed per cluster for accuracy)
    centers = np.zeros_like(S)
    centers[nz] = S[nz] / cnt[nz, None]
    return float(np.sum((X - centers[lab]) ** 2))


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["k"])
    if X.ndim != 2:
        return False
    n = X.shape[0]
    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1 or (solution.size and solution.dtype.kind not in "iu"):
            return False
        lab = solution.astype(np.int64)
    elif not isinstance(solution, (list, tuple)):
        return False
    else:
        vals = []
        for v in solution:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return False
            vals.append(int(v))
        lab = np.array(vals, dtype=np.int64)
    if lab.shape != (n,):
        return False
    if n == 0:
        return True
    if lab.min() < 0 or lab.max() >= k:
        return False
    cost = _cost(X, lab, k)

    from sklearn.cluster import KMeans
    try:
        ref_lab = KMeans(n_clusters=k, random_state=0).fit(X).labels_.astype(np.int64)
    except Exception:
        ref_lab = np.zeros(n, dtype=np.int64)   # what the reference solve() returns when sklearn fails
    ref_cost = _cost(X, ref_lab, k)
    return bool(cost <= _SLACK * ref_cost + 1e-9 * max(1.0, ref_cost))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
