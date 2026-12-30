"""Validator for the kmeans task.

Accepted: a 1-D sequence of n integer labels (ints or integral floats) such that
  * labels lie in [0, k) and exactly k distinct labels are used (K non-empty disjoint clusters),
  * the labelling is a converged k-means (Lloyd) solution: every sample is assigned to a nearest cluster mean
    of the clustering itself (ties up to 1e-6 relative in squared distance are allowed),
  * its within-cluster sum of squares is at most 1.3 x that of a deterministic baseline
    (sklearn KMeans, k-means++ init, n_init=1, random_state=0, i.e. the reference algorithm with a fixed seed).
Rationale: k-means is NP-hard and the reference itself (k-means++ with a random seed) lands in local optima
that differ by a few percent (up to ~25% for k = 4..5); the fixed-point condition rejects unconverged/cheap
approximations and arbitrary relabelings, the cost bound rejects degenerate or badly wrong clusterings.
Cluster ids are arbitrary (any permutation of labels is accepted).
"""
import numpy as np

COST_FACTOR = 1.3
TIE_REL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _int_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        flat = a.ravel().tolist()
        if any(isinstance(v, (str, bytes, bool, np.bool_)) or v is None for v in flat):
            return None
        a = np.array([float(v) for v in flat], dtype=np.float64).reshape(a.shape)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _sse(X, labels, k):
    counts = np.bincount(labels, minlength=k).astype(np.float64)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    means = sums / np.maximum(counts, 1.0)[:, None]
    diff = X - means[labels]
    return float(np.sum(diff * diff)), means


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1:
        return False
    N = X.shape[0]
    lab = _int_array(solution)
    if lab is None or lab.shape != (N,):
        return False
    if N == 0:
        return True
    if lab.min() < 0 or lab.max() >= k:
        return False
    if np.unique(lab).shape[0] != min(k, N):
        return False
    sse, means = _sse(X, lab, k)
    # Lloyd fixed point: each sample is (up to ties) nearest to its own cluster mean
    xn = np.einsum("ij,ij->i", X, X)
    mn = np.einsum("ij,ij->i", means, means)
    B = max(1, int(4_000_000 // max(1, k)))
    for s in range(0, N, B):
        Xb = X[s:s + B]
        D = xn[s:s + B, None] + mn[None, :] - 2.0 * (Xb @ means.T)
        own_diff = Xb - means[lab[s:s + B]]
        own = np.einsum("ij,ij->i", own_diff, own_diff)
        best = np.min(D, axis=1)
        slack = TIE_REL * (own + xn[s:s + B] + float(np.max(mn))) + 1e-12
        if np.any(own > best + slack):
            return False
    # cost compared with the reference algorithm run with a fixed seed
    import warnings
    from sklearn.cluster import KMeans
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        base = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X)
    base_lab = np.asarray(base.labels_, dtype=np.int64)
    base_sse, _ = _sse(X, base_lab, k)
    return sse <= COST_FACTOR * base_sse + 1e-12 * max(1.0, base_sse)
