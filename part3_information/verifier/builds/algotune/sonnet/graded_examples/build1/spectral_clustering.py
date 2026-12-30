"""Validator for the spectral_clustering task.

Output: dict with "labels" (length n integer array/list; optional "n_clusters" that must equal the requested k).
Checks:
  * labels: length n, finite integer-valued entries (no bools), exactly min(k, n) distinct cluster ids
  * quality: normalized-cut objective  sum_c cut(c, rest) / vol(c)  (diagonal ignored) must not exceed the
    reference (sklearn SpectralClustering, random_state=42) value by more than 5% (+0.005 absolute)
  * anti-shortcut: labels must not coincide (ARI/NMI/match >= 0.985) with the trivial "most similar of k seed
    columns" assignment unless the reference clustering itself does.
"""
import warnings
import numpy as np

_REL_TOL = 0.05
_ABS_TOL = 5e-3
_HACK_THR = 0.985


def _clean_labels(x, n):
    if isinstance(x, np.ndarray):
        a = x
    elif isinstance(x, (list, tuple)):
        a = np.asarray(x)
    else:
        return None
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in 'iu':
        out = a.astype(np.int64)
    elif a.dtype.kind == 'f':
        if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)) or np.any(np.abs(a) > 1e9):
            return None
        out = a.astype(np.int64)
    else:  # bool, object, str ...
        return None
    return out


def _relabel(lab):
    _, inv = np.unique(lab, return_inverse=True)
    return inv.astype(np.int64)


def _ncut(W0, lab):
    """Normalized cut of a partition; W0 has zero diagonal."""
    inv = _relabel(lab)
    c = int(inv.max()) + 1
    P = np.zeros((W0.shape[0], c))
    P[np.arange(W0.shape[0]), inv] = 1.0
    deg = W0.sum(axis=1)
    vol = P.T @ deg                      # volume of each cluster
    inside = np.einsum('ij,ij->j', P, W0 @ P)   # sum of within-cluster weights (both directions)
    cut = vol - inside
    ok = vol > 0
    return float(np.sum(cut[ok] / vol[ok]))


def _ref_labels(S, k):
    from sklearn.cluster import SpectralClustering
    n = S.shape[0]
    if k >= n:
        return np.arange(n)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        try:
            lab = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans',
                                     random_state=42).fit_predict(S)
        except Exception:
            lab = np.zeros(n, dtype=int)
    return np.asarray(lab)


def _own_labels(W0, k):
    """Fallback reference: Ng-Jordan-Weiss spectral clustering."""
    from sklearn.cluster import KMeans
    n = W0.shape[0]
    d = np.maximum(W0.sum(axis=1), 1e-12)
    dis = 1.0 / np.sqrt(d)
    M = W0 * dis[:, None] * dis[None, :]
    w, v = np.linalg.eigh((M + M.T) / 2)
    U = v[:, np.argsort(w)[::-1][:k]]
    nr = np.linalg.norm(U, axis=1, keepdims=True)
    nr[nr == 0] = 1.0
    U = U / nr
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(U)


def _close_to(lab, h):
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    if float(np.mean(lab == h)) >= _HACK_THR:
        return True
    if adjusted_rand_score(lab, h) >= _HACK_THR:
        return True
    if normalized_mutual_info_score(lab, h) >= _HACK_THR:
        return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'labels' not in solution:
            return False
        S = np.asarray(problem['similarity_matrix'], dtype=np.float64)
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
            return False
        n = S.shape[0]
        k = int(problem['n_clusters'])
        if k < 1:
            return False
        if 'n_clusters' in solution:
            nk = solution['n_clusters']
            if isinstance(nk, (bool, np.bool_)) or not isinstance(nk, (int, np.integer)) or int(nk) != k:
                return False
        lab = _clean_labels(solution['labels'], n)
        if lab is None:
            return False
        if n == 0:
            return True
        if len(np.unique(lab)) != min(k, n):
            return False
        if k >= n:
            return True  # every point its own cluster (all distinct): the unique valid answer up to renaming
        W0 = np.clip(S, 0.0, None).copy()
        np.fill_diagonal(W0, 0.0)
        W0 = (W0 + W0.T) / 2.0

        ref = _clean_labels(_ref_labels(S, k), n)
        if ref is None or len(np.unique(ref)) != k:
            ref = _own_labels(W0, k)
        ref_ncut = _ncut(W0, ref)
        if _ncut(W0, lab) > ref_ncut * (1.0 + _REL_TOL) + _ABS_TOL:
            return False

        # shortcut guard: "assign each point to its most similar seed among k columns"
        starts = {0, max(0, n // 2 - k // 2), max(0, n - k)}
        for s in sorted(starts):
            if s + k > n:
                continue
            for M in (S, np.clip(S, 0.0, 1.0)):
                h = np.argmax(M[:, s:s + k], axis=1)
                if _close_to(lab, h) and not _close_to(ref, h):
                    return False
        return True
    except Exception:
        return False
