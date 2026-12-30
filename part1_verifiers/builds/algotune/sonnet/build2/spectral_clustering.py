"""Validator for spectral_clustering.

The problem contains only the similarity matrix S and n_clusters = k (the true labels mentioned in the description are not part of
the generated problem), so quality is judged by the normalised-cut objective that spectral clustering relaxes:
  Ncut(labels) = sum_c cut(c, not c) / vol(c)   (vol includes the diagonal, as degrees d_i = sum_j S_ij).
Accepted iff
  * solution["labels"] is a length-n vector of integers using exactly min(k, n) distinct values (each cluster non-empty);
  * if "n_clusters" is present it equals k;
  * Ncut(labels) <= 1.10 * Ncut(reference) + 1e-9, the reference being sklearn SpectralClustering(affinity="precomputed",
    assign_labels="kmeans", random_state=42) as in the task (other legitimate variants - kmeans seeds, discretize, cluster_qr -
    land within ~7% of it; random or row-wise k-means labelings are much worse on structured instances).
Label names are arbitrary (any permutation is accepted).
"""
import warnings

import numpy as np

_REL = 0.10


def _ncut(S, lab):
    d = S.sum(axis=1)
    _, inv = np.unique(lab, return_inverse=True)
    c = inv.max() + 1
    M = np.zeros((c, lab.shape[0]))
    M[inv, np.arange(lab.shape[0])] = 1.0
    vol = M @ d
    within = np.einsum("ci,ij,cj->c", M, S, M)
    cut = vol - within
    return float(np.sum(cut / np.maximum(vol, 1e-300)))


def _check(problem, solution):
    from sklearn.cluster import SpectralClustering

    S = np.asarray(problem["similarity_matrix"], dtype=float)
    k = int(problem["n_clusters"])
    if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)) or k < 1:
        return False
    N = S.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    raw = solution["labels"]
    if isinstance(raw, (str, bytes, dict)) or raw is None:
        return False
    lab = np.asarray(raw)
    if lab.ndim != 1 or lab.shape[0] != N or lab.dtype == object or lab.dtype.kind in "USVcb":
        return False
    if lab.dtype.kind == "f":
        if not np.all(np.isfinite(lab)) or not np.all(lab == np.round(lab)):
            return False
    elif lab.dtype.kind not in "iu":
        return False
    lab = lab.astype(np.int64)
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer, float, np.floating)):
            return False
        if int(nc) != nc or int(nc) != k:
            return False
    expected = min(k, N)
    if np.unique(lab).shape[0] != expected:
        return False
    if k >= N:
        return True
    if k == 1:
        return True
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            ref = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                     random_state=42).fit_predict(S)
        except Exception:
            ref = np.zeros(N, dtype=np.int64)
    ref_nc = _ncut(S, np.asarray(ref, dtype=np.int64))
    return _ncut(S, lab) <= (1.0 + _REL) * ref_nc + 1e-9


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):
            return bool(_check(problem, solution))
    except Exception:
        return False
