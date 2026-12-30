"""Validator for the kmeans task.

Solution: a list of n integer labels in [0, k).  K-means is NP-hard and the reference (one sklearn
KMeans run, unseeded) is itself only a local optimum, so a labelling is accepted iff it is a converged
k-means solution of comparable quality:
  * exactly k non-empty clusters (fewer only if X has fewer than k distinct points),
  * it is a Lloyd fixed point up to round-off: re-assigning every point to its nearest cluster mean
    lowers the within-cluster sum of squares by at most 1e-4 relative (sklearn's converged outputs give
    ~1e-16; stopping Lloyd early gives ~1e-3), and
  * its cost is at most 2.5x the cost of a deterministic sklearn KMeans run (k-means++, n_init=1,
    random_state=0).  Single sklearn runs were measured up to ~2.3x worse than the best known clustering
    on tiny instances (k = 3), so this only rejects grossly bad answers.
"""
import numbers

import numpy as np

FIXED_POINT_RTOL = 1e-4
COST_FACTOR = 2.5


def _labels(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        out = np.empty(n, dtype=np.int64)
        for i, e in enumerate(a):
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                out[i] = int(e)
            elif isinstance(e, (float, np.floating)) and float(e).is_integer():
                out[i] = int(e)
            else:
                return None
        return out
    return None


def _cost_and_centers(X, lab, k):
    counts = np.bincount(lab, minlength=k).astype(np.float64)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, lab, X)
    used = counts > 0
    C = sums[used] / counts[used][:, None]
    remap = -np.ones(k, dtype=np.int64)
    remap[np.nonzero(used)[0]] = np.arange(C.shape[0])
    diff = X - C[remap[lab]]
    return float(np.einsum("ij,ij->", diff, diff)), C


def _min_sqdist(X, C):
    # exact (difference-based) nearest-centre squared distances, chunked
    out = np.empty(X.shape[0])
    step = max(1, int(4e6 // max(C.shape[0] * X.shape[1], 1)))
    for s in range(0, X.shape[0], step):
        d = X[s:s + step, None, :] - C[None, :, :]
        out[s:s + step] = np.einsum("ijk,ijk->ij", d, d).min(axis=1)
    return out


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = problem["k"]
    if isinstance(k, bool) or int(k) != k:
        return False
    k = int(k)
    if X.ndim != 2 or k < 1:
        return False
    n = X.shape[0]
    lab = _labels(solution, n)
    if lab is None:
        return False
    if n == 0:
        return True
    if np.any(lab < 0) or np.any(lab >= k):
        return False

    n_distinct = np.unique(X, axis=0).shape[0]
    used = np.unique(lab).size
    if used < min(k, n_distinct):
        return False

    cost, C = _cost_and_centers(X, lab, k)
    if not np.isfinite(cost):
        return False

    # Lloyd fixed point (up to tolerance)
    best = float(_min_sqdist(X, C).sum())
    if cost - best > FIXED_POINT_RTOL * cost + 1e-12:
        return False

    # quality versus a deterministic k-means++ run
    import warnings
    from sklearn.cluster import KMeans
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref_lab = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X).labels_
    ref_cost, _ = _cost_and_centers(X, np.asarray(ref_lab, dtype=np.int64), k)
    return bool(cost <= COST_FACTOR * ref_cost + 1e-12)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
