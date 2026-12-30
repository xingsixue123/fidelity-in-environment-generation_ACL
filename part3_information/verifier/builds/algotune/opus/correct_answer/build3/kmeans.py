"""Validator for the kmeans task.

The answer is a list of N integer labels in [0, k).  The reference is a single, unseeded
k-means++ run (sklearn KMeans), whose cost varies a lot between runs (on these
instances up to +128% / +44% above the best known for k = 3 / 4, a few % for larger k),
so "correct" cannot mean "matches the reference" or "within 1% of the best".  Instead:

Let C(labels) = sum_i ||x_i - mean of x_i's cluster||^2 (the within-cluster sum of
squares of the labelling) and C_base the cost of a seeded sklearn KMeans run
(n_init=1, random_state=0) computed here.
  * Path 1 (converged k-means): the labelling uses all k clusters and is a Lloyd fixed
    point -- every point is assigned to a nearest cluster mean (ties within 1e-8 of the
    data's mean squared spread tolerated) -- and C <= 2.5 * C_base (sanity cap that
    rejects degenerate fixed points).  Every sklearn KMeans output satisfies this.
  * Path 2 (any other labelling, e.g. mini-batch or non-converged output): accepted only
    if C <= C_base * (1 + 1e-9), i.e. at least as good as a genuine k-means++ run.
Random/constant labels, unconverged Lloyd iterations, out-of-range labels and wrong
lengths are rejected.  Label values are arbitrary names (any permutation accepted).
"""
import numpy as np


def _labels(x, N):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.ndim != 1 or a0.shape[0] != N:
        return None
    if N == 0:
        return np.zeros(0, dtype=np.int64)
    if a0.dtype.kind in "iu":
        return a0.astype(np.int64)
    if a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        return a0.astype(np.int64)
    if a0.dtype.kind == "O":
        vals = []
        for v in a0.tolist():
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            vals.append(int(v))
        return np.array(vals, dtype=np.int64)
    return None


def _cost_and_fixed_point(X, lab, k):
    N, d = X.shape
    counts = np.bincount(lab, minlength=k).astype(np.float64)
    sums = np.zeros((k, d))
    np.add.at(sums, lab, X)
    used = counts > 0
    mu = np.zeros((k, d))
    mu[used] = sums[used] / counts[used][:, None]
    diff = X - mu[lab]
    cost = float(np.sum(diff * diff))
    # squared distances to all used means
    M = mu[used]
    x2 = np.einsum("ij,ij->i", X, X)
    m2 = np.einsum("ij,ij->i", M, M)
    D = x2[:, None] + m2[None, :] - 2.0 * (X @ M.T)
    own = np.einsum("ij,ij->i", diff, diff)
    best = np.min(D, axis=1)
    scale = float(np.mean(np.sum((X - X.mean(axis=0)) ** 2, axis=1)))
    fixed = bool(np.all(own <= best + 1e-8 * max(scale, 1e-300)))
    return cost, fixed, int(np.count_nonzero(used))


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1:
        return False
    N = X.shape[0]
    lab = _labels(solution, N)
    if lab is None:
        return False
    if N == 0:
        return True
    if np.any(lab < 0) or np.any(lab >= k):
        return False
    cost, fixed, nused = _cost_and_fixed_point(X, lab, k)

    from sklearn.cluster import KMeans

    kk = min(k, N)
    base = KMeans(n_clusters=kk, n_init=1, random_state=0).fit(X)
    c_base, _, _ = _cost_and_fixed_point(X, base.labels_.astype(np.int64), kk)
    if fixed and nused == min(k, N) and cost <= 2.5 * c_base:
        return True
    return cost <= c_base * (1.0 + 1e-9) + 1e-12


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
