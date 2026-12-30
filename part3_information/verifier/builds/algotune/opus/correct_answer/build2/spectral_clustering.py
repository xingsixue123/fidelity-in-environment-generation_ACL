"""Validator for the spectral_clustering task.

Generated problems carry no ground-truth labels (despite the description), and clusterings of noisy instances are
not unique: legitimate spectral clusterings (other k-means seeds, 'discretize' / 'cluster_qr' label assignment,
Ng-Jordan-Weiss row normalisation, other eigensolvers) can have an ARI as low as ~0.25 with the reference.
The labelling is therefore judged by the objective spectral clustering optimises: the k-means cost of the labels
in the spectral embedding of the similarity matrix (computed exactly as the reference does: sklearn
spectral_embedding, normalised Laplacian, n_components = n_clusters, random_state = 42). With
  c_sub = cost of the submitted labels, c_ref = cost of the reference labels (k-means on that embedding,
  n_init = 10, random_state = 42, i.e. the reference solve), c_one = cost of putting everything in one cluster,
the normalised excess e = (c_sub - c_ref) / (c_one - c_ref) must be <= 0.5. Observed: sklearn variants
e <= 0.03, other legitimate spectral variants e <= 0.43, random / index-block labels e >= 0.89.
Also required: one integer label per sample (any integer ids), exactly min(n_clusters, n_samples) distinct
labels. The optional "n_clusters" output key, if present, must equal the requested number of clusters.
"""
import numbers
import warnings

import numpy as np
from sklearn.cluster import k_means
from sklearn.manifold import spectral_embedding

_MAX_EXCESS = 0.5


def _as_labels(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        out = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
            out.append(int(e))
        return np.array(out, dtype=np.int64)
    return None


def _kmeans_cost(E, labels):
    _, inv = np.unique(labels, return_inverse=True)
    inv = inv.ravel()
    kk = int(inv.max()) + 1 if inv.size else 0
    C = np.zeros((kk, E.shape[1]))
    cnt = np.bincount(inv, minlength=kk).astype(np.float64)
    np.add.at(C, inv, E)
    C /= cnt[:, None]
    return float(np.sum((E - C[inv]) ** 2))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    S = np.asarray(problem["similarity_matrix"], dtype=np.float64)
    k = int(problem["n_clusters"])
    if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
        return False
    n = S.shape[0]
    if not isinstance(solution, dict) or "labels" not in solution:
        return False
    if "n_clusters" in solution:
        nc = solution["n_clusters"]
        if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, numbers.Integral) or int(nc) != k:
            return False
    labels = _as_labels(solution["labels"], n)
    if labels is None:
        return False
    if n == 0:
        return True
    if np.unique(labels).size != min(k, n):
        return False
    if k >= n or k == 1:
        return True                                  # every point alone / everything together: unique answer

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        E = spectral_embedding(S, n_components=k, random_state=42, drop_first=False)
        _, ref_labels, _ = k_means(E, k, random_state=42, n_init=10)
    if not np.all(np.isfinite(E)):
        return False
    c_sub = _kmeans_cost(E, labels)
    c_ref = _kmeans_cost(E, np.asarray(ref_labels))
    c_one = float(np.sum((E - E.mean(axis=0)) ** 2))
    denom = c_one - c_ref
    if denom <= 1e-12 * max(c_one, 1e-300):
        return True                                  # no clustering structure at all in the embedding
    excess = (c_sub - c_ref) / denom
    return bool(excess <= _MAX_EXCESS)
