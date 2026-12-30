import warnings
import numpy as np
from sklearn.cluster import KMeans


def _parse_int_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return obj.astype(np.int64)
    if isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        vals = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                return None
            vals.append(int(item))
        return np.array(vals, dtype=np.int64)
    return None


def _normalized_cut(W0: np.ndarray, deg: np.ndarray, labels: np.ndarray) -> float:
    uniq, inv = np.unique(labels, return_inverse=True)
    k_used = uniq.shape[0]
    n = W0.shape[0]
    M = np.zeros((n, k_used), dtype=np.float64)
    M[np.arange(n), inv] = 1.0
    vol = M.T @ deg
    within = np.sum(M * (W0 @ M), axis=0)
    cut = np.maximum(0.0, vol - within)
    pos = vol > 1e-12
    return float(np.sum(cut[pos] / vol[pos]))


def _spectral_reference_ncuts(W0: np.ndarray, deg: np.ndarray, k: int):
    inv_sqrt = np.where(deg > 1e-12, 1.0 / np.sqrt(np.maximum(deg, 1e-12)), 0.0)
    S = (W0 * inv_sqrt[:, None]) * inv_sqrt[None, :]
    S = 0.5 * (S + S.T)
    _, vecs = np.linalg.eigh(S)
    V = vecs[:, -k:]

    # Shi-Malik (matches sklearn SpectralClustering embedding D^{-1/2} V)
    U_sm = V * inv_sqrt[:, None]
    # Ng-Jordan-Weiss (row-normalized V)
    norms = np.linalg.norm(V, axis=1, keepdims=True)
    U_njw = np.where(norms > 1e-12, V / np.maximum(norms, 1e-12), 0.0)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        l_sm = KMeans(n_clusters=k, n_init=3, random_state=42).fit_predict(U_sm)
        l_njw = KMeans(n_clusters=k, n_init=3, random_state=42).fit_predict(U_njw)

    nc_sm = _normalized_cut(W0, deg, l_sm)
    nc_njw = _normalized_cut(W0, deg, l_njw)
    return nc_sm, nc_njw


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "similarity_matrix" not in problem or "n_clusters" not in problem:
            return False
        if "labels" not in solution:
            return False

        W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
        if W.ndim != 2 or W.shape[0] != W.shape[1] or not np.all(np.isfinite(W)):
            return False
        n = W.shape[0]

        k_raw = problem["n_clusters"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if k < 1:
            return False

        # Optional n_clusters key in solution (present in description.txt, omitted in reference solve())
        if "n_clusters" in solution:
            sk = solution["n_clusters"]
            if isinstance(sk, (bool, np.bool_)) or not isinstance(sk, (int, np.integer)):
                return False
            sk_int = int(sk)
            if k <= n:
                if sk_int != k:
                    return False
            else:
                if sk_int not in (k, n):
                    return False

        labels = _parse_int_1d(solution["labels"], n)
        if labels is None:
            return False
        if n == 0:
            return True

        if int(np.min(labels)) < 0 or int(np.max(labels)) >= k:
            return False

        n_used = int(np.unique(labels).shape[0])
        if k >= n:
            return bool(n_used == n)

        # Must use all k clusters (prevents collapsing clusters to trivially achieve NCut = 0)
        if n_used != k:
            return False

        if k == 1:
            return True

        # Evaluate normalized cut against deterministic Shi-Malik and NJW spectral references
        W0 = np.maximum(0.5 * (W + W.T), 0.0)
        np.fill_diagonal(W0, 0.0)
        deg = np.sum(W0, axis=1)

        if float(np.sum(deg)) <= 1e-12:
            # Completely disconnected (zero off-diagonal similarity): any k-way partition is optimal
            return True

        nc_sol = _normalized_cut(W0, deg, labels)
        nc_sm, nc_njw = _spectral_reference_ncuts(W0, deg, k)
        nc_min = min(nc_sm, nc_njw)
        nc_max = max(nc_sm, nc_njw)

        gap_to_random = max(float(k - 1) - nc_min, 0.0)
        thresh = nc_max + 0.10 * gap_to_random + 1e-3
        if nc_sol > thresh:
            return False

        return True
    except Exception:
        return False
