"""Validator for the spectral-clustering task.

The problem exposes only the similarity matrix and the requested number of
clusters, so correctness is judged against the reference spectral partition in
the same normalised-Laplacian embedding that spectral clustering uses.
"""
import numpy as np
import scipy.linalg
from sklearn.cluster import SpectralClustering


def _parse_labels(values, n, k):
    arr = np.asarray(values)
    if arr.shape != (n,):
        return None
    out = np.empty(n, dtype=np.int64)
    for i, v in enumerate(arr.reshape(-1)):
        if isinstance(v, (bool, np.bool_)):
            return None
        fv = float(v)
        if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
            return None
        iv = int(round(fv))
        if iv < 0 or iv >= k:
            return None
        out[i] = iv
    return out


def _embedding(W, ncomp):
    n = W.shape[0]
    deg = np.maximum(W.sum(axis=1), 1e-12)
    inv_sqrt = 1.0 / np.sqrt(deg)
    Lsym = np.eye(n) - (inv_sqrt[:, None] * W * inv_sqrt[None, :])
    Lsym = (Lsym + Lsym.T) / 2.0
    ncomp = min(ncomp, n)
    vals, vecs = scipy.linalg.eigh(Lsym, subset_by_index=[0, ncomp - 1])
    return vecs


def _within_cluster_variance(E, labels):
    total = 0.0
    for c in np.unique(labels):
        pts = E[labels == c]
        if len(pts) == 0:
            continue
        mean = pts.mean(axis=0)
        total += float(np.sum((pts - mean) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        W = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if W.ndim != 2 or W.shape[0] != W.shape[1] or k < 1:
            return False
        n = W.shape[0]
        if not np.all(np.isfinite(W)):
            return False

        labels = _parse_labels(solution["labels"], n, k)
        if labels is None:
            return False
        # Exactly the requested number of non-empty clusters.
        if len(np.unique(labels)) != min(k, n):
            return False

        W = np.clip((W + W.T) / 2.0, 0.0, None)

        if k >= n:
            return len(np.unique(labels)) == n

        model = SpectralClustering(
            n_clusters=k,
            affinity="precomputed",
            assign_labels="kmeans",
            random_state=42,
        )
        ref_labels = np.asarray(model.fit_predict(W), dtype=np.int64)

        E = _embedding(W, k)
        user_obj = _within_cluster_variance(E, labels)
        ref_obj = _within_cluster_variance(E, ref_labels)
        # Different k-means starts may converge to different local optima of the
        # same spectral embedding; allow a modest relative margin for those
        # legitimate alternatives, but reject clearly inferior partitions.
        return user_obj <= ref_obj * (1.0 + 5e-2) + 1e-6
    except Exception:
        return False
