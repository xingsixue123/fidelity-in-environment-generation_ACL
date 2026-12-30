import numpy as np


def _ncut(W, deg, lab_idx, k):
    """Normalised cut of a partition (graph without self loops); isolated clusters contribute 0."""
    n = W.shape[0]
    H = np.zeros((n, k))
    H[np.arange(n), lab_idx] = 1.0
    within = np.einsum("ij,ij->j", H, W @ H)
    vol = deg @ H
    cut = vol - within
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(vol > 0, cut / vol, 0.0)
    return float(np.sum(t))


def _reference_labels(S, k):
    n = S.shape[0]
    if k >= n:
        return np.arange(n)
    try:
        from sklearn.cluster import SpectralClustering
        model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42)
        return np.asarray(model.fit_predict(S))
    except Exception:
        from sklearn.cluster import KMeans
        W = S.copy()
        np.fill_diagonal(W, 0.0)
        d = W.sum(1)
        d[d == 0] = 1.0
        M = W / np.sqrt(d[:, None] * d[None, :])
        w, V = np.linalg.eigh(M)
        U = V[:, -k:]
        return KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(U)


def is_solution(problem, solution) -> bool:
    try:
        S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)) or k < 1:
            return False
        n = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        # the reported number of clusters (listed in the output format; the benchmark's own reference
        # solver omits it) must be consistent with the request when present
        if "n_clusters" in solution:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer, float, np.floating)):
                return False
            if int(nc) != nc or int(nc) != k:
                return False
        lab = solution["labels"]
        if isinstance(lab, (str, bytes, dict)) or lab is None:
            return False
        lab = np.asarray(lab)
        if lab.shape != (n,):
            return False
        if lab.dtype.kind == "f":
            if not np.all(np.isfinite(lab)) or not np.all(lab == np.round(lab)):
                return False
        elif lab.dtype.kind not in "iu":
            return False
        lab = lab.astype(np.int64)
        uniq, idx = np.unique(lab, return_inverse=True)
        idx = np.asarray(idx).ravel()
        # exactly k non-empty clusters (all points separate if k >= n)
        if len(uniq) != min(k, n):
            return False
        if k >= n:
            return True
        kk = len(uniq)
        W = S.copy()
        np.fill_diagonal(W, 0.0)
        W = 0.5 * (W + W.T)
        deg = W.sum(1)
        ref = _reference_labels(S, k)
        _, ridx = np.unique(ref, return_inverse=True)
        ridx = np.asarray(ridx).ravel()
        kr = int(ridx.max()) + 1
        # (a) agreement with the reference spectral clustering (adjusted Rand index)
        from sklearn.metrics import adjusted_rand_score
        if adjusted_rand_score(ridx, idx) >= 0.85:
            return True
        # (b) a partition that is as good as the reference one for the objective spectral clustering relaxes
        #     (normalised cut).  A random k-way partition has expected normalised cut k-1.
        n_sol = _ncut(W, deg, idx, kk)
        n_ref = _ncut(W, deg, ridx, kr)
        base = float(k - 1)
        gate = n_ref + 0.05 * max(base - n_ref, 0.0) + 1e-9
        return bool(n_sol <= gate)
    except Exception:
        return False
