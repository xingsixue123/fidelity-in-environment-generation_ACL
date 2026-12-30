"""Validator for spectral_clustering.

Accepted iff solution["labels"] holds one integer label per sample using exactly min(n_clusters, n_samples)
distinct values (an optional "n_clusters" entry must equal the requested number), and the partition is as good a
spectral clustering as the reference method gives: its normalized cut
    NCut = sum_c cut(c, rest) / vol(c)      (similarity matrix with zero diagonal)
is <= 1.05 * B + 1e-6, where B is the worst NCut among deterministic runs of the reference method
(sklearn SpectralClustering random_state=42, i.e. the reference solve(), and k-means with seeds 0..2 on the
spectral embedding computed with seed 0). Taking the worst of several legitimate runs absorbs the k-means randomness of the
reference; degenerate or low-quality partitions are rejected. Label values / permutation are free.
"""
import warnings

import numpy as np

_SLACK = 1.05
_ABS = 1e-6


def _ncut(W, deg, lab):
    """sum over clusters of cut(c, rest) / vol(c), vectorised through the one-hot membership matrix."""
    _, inv = np.unique(lab, return_inverse=True)
    H = np.zeros((lab.size, int(inv.max()) + 1))
    H[np.arange(lab.size), inv] = 1.0
    vol = H.T @ deg
    assoc = np.sum((W @ H) * H, axis=0)
    cut = np.maximum(vol - assoc, 0.0)
    terms = np.where(cut > 0, cut / np.maximum(vol, 1e-300), 0.0)
    return float(terms.sum())


def _bar(S, k):
    from sklearn.cluster import KMeans, SpectralClustering
    from sklearn.manifold import spectral_embedding
    labs = []
    try:
        labs.append(SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                       random_state=42).fit_predict(S))
    except Exception:
        labs.append(np.zeros(S.shape[0], dtype=int))  # what the reference solve() returns on failure
    try:
        E = spectral_embedding(S, n_components=k, random_state=0, drop_first=False)
        for rs in range(3):
            labs.append(KMeans(n_clusters=k, random_state=rs, n_init=10).fit(E).labels_)
    except Exception:
        pass
    return labs


def _check(problem, solution):
    S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = problem["n_clusters"]
    if isinstance(k, (bool, np.bool_)) or not isinstance(k, (int, np.integer)):
        return False
    k = int(k)
    if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
        return False
    n = S.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer)) or int(nc) != k:
            return False
    lab = solution["labels"]
    if isinstance(lab, (str, bytes, dict)) or lab is None:
        return False
    if isinstance(lab, np.ndarray):
        if lab.ndim != 1 or (lab.size and lab.dtype.kind not in "iu"):
            return False
        lab = lab.astype(np.int64)
    elif not isinstance(lab, (list, tuple)):
        return False
    else:
        vals = []
        for v in lab:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return False
            vals.append(int(v))
        lab = np.array(vals, dtype=np.int64)
    if lab.shape != (n,):
        return False
    if n == 0:
        return True
    if np.unique(lab).size != min(k, n):
        return False
    if k >= n or k == 1:
        return True   # every sample in its own cluster / a single cluster: the only possible partition

    W = S.copy()
    np.fill_diagonal(W, 0.0)
    deg = W.sum(axis=1)
    val = _ncut(W, deg, lab)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cands = _bar(S, k)
    if not cands:
        return False
    bar = max(_ncut(W, deg, np.asarray(c)) for c in cands)
    return bool(val <= _SLACK * bar + _ABS)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
