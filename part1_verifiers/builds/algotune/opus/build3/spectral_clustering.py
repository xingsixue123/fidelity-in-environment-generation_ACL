"""Validator for the spectral_clustering task.

The problem contains no ground truth, and spectral clustering has no unique answer (the k-means step is
randomised and many instances have weak cluster structure), so a clustering is judged by the objective that
spectral clustering relaxes: the normalised cut of the similarity graph,
    ncut(L) = sum_c cut(C_c, rest) / vol(C_c),  vol(C) = sum_{i in C} deg_i,  deg_i = sum_j W_ij.
Accepted: {"labels": L, ...} (list/array of N non-negative integers; an optional "n_clusters" entry must equal
the requested number) such that
  * exactly min(k, N) distinct labels are used (cluster ids are arbitrary),
  * ncut(L) <= ncut_ref + min(0.15 * gap, 0.25 * ncut_ref + 0.01 * gap) + 1e-9 k,
    gap = max(ncut_rand - ncut_ref, 0),
    where ncut_ref is the cut of the reference (sklearn SpectralClustering, random_state=42, recomputed here) and
    ncut_rand = (k - 1)(1 - trace(W) / sum(W)) is the expected cut of a uniformly random labelling. I.e. the
    answer may lose at most 15% of the reference's improvement over a random partition and be at most 1.25x the
    reference's cut (the 0.01 * gap term only matters when the reference cut is ~0).
Measured on generated instances (n = 2..50): sklearn with other seeds / lobpcg / discretize pass 100%,
Ng-Jordan-Weiss 99%, cluster_qr 95%; the reference with 5% / 10% / 20% of labels randomised passes 56% / 8% /
0%; one giant cluster + lowest-degree singletons 2% (only where those nodes are nearly isolated, so the cut is
genuinely ~0); degree-quantile splits and random labels 0%.
"""
import numpy as np

FRACTION = 0.15
RATIO = 0.25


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


def _ncut(W, deg, labels, k):
    import scipy.sparse as sp
    _, inv = np.unique(labels, return_inverse=True)
    c = int(inv.max()) + 1
    H = sp.csr_matrix((np.ones(labels.shape[0]), (np.arange(labels.shape[0]), inv)), shape=(labels.shape[0], c))
    WH = np.asarray(H.T @ W).T                      # N x c
    assoc = np.asarray(H.multiply(WH).sum(axis=0)).ravel()
    vol = np.asarray(H.T @ deg).ravel()
    if np.any(vol <= 0):
        return np.inf
    return float(np.sum((vol - assoc) / vol)) + max(0, k - c)


def _check(problem, solution):
    W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = int(problem["n_clusters"])
    if W.ndim != 2 or W.shape[0] != W.shape[1] or k < 1:
        return False
    N = W.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    if "n_clusters" in solution:
        try:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, np.bool_)) or float(nc) != k:
                return False
        except Exception:
            return False
    lab = _int_array(solution["labels"])
    if lab is None or lab.shape != (N,):
        return False
    if N == 0:
        return True
    if lab.min() < 0:
        return False
    if np.unique(lab).shape[0] != min(k, N):
        return False
    if k >= N:
        return True  # every point is its own cluster (the reference does the same)
    Wsym = (W + W.T) / 2.0
    deg = Wsym.sum(axis=1)
    total = float(deg.sum())
    if not (total > 0):
        return False
    nc_sol = _ncut(Wsym, deg, lab, k)
    # reference clustering, recomputed deterministically
    import warnings
    from sklearn.cluster import SpectralClustering
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                 random_state=42).fit_predict(W)
    nc_ref = _ncut(Wsym, deg, np.asarray(ref, dtype=np.int64), k)
    nc_rand = (k - 1) * (1.0 - float(np.trace(Wsym)) / total)
    gap = max(nc_rand - nc_ref, 0.0)
    allowed = nc_ref + min(FRACTION * gap, RATIO * nc_ref + 0.01 * gap) + 1e-9 * k
    return bool(nc_sol <= allowed)
