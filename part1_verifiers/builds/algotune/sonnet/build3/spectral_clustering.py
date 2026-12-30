"""Validator for spectral_clustering.

The problem only contains 'similarity_matrix' and 'n_clusters' (the 'true_labels' mentioned in the text are NOT
provided), so correctness is judged from the graph itself, using the quantity normalised spectral clustering
approximately minimises: the normalised cut  NCut(labels) = sum_c cut(C_c, V \\ C_c) / vol(C_c)
(W = similarity matrix with its diagonal removed, vol = sum of degrees).

solution = {'labels': [...], 'n_clusters': k (optional)}  (the reference returns only 'labels'). Accepted iff
  * labels: one integer per sample (ints only; numpy arrays allowed), exactly n_clusters distinct values (cluster names
    are arbitrary); if 'n_clusters' is given it must equal the problem's n_clusters;
  * NCut(labels) <= 1.10 * NCut_ref + 1e-6, where NCut_ref is the NCut of the reference partition
    (sklearn SpectralClustering(affinity='precomputed', assign_labels='kmeans', random_state=42));
  * and, to rule out labellings that are barely better than random on instances where even the reference partition is
    weak, NCut(labels) <= NCut_ref + 0.5 * (NCut_shuffled - NCut_ref), where NCut_shuffled is the mean NCut of random
    permutations of the reference labels (same cluster sizes).
Cluster sizes / names / the particular eigen-solver are free. Different sklearn variants (other seeds, 'discretize'),
Ng-Jordan-Weiss and Shi-Malik style implementations are within these bounds; random labellings, one giant cluster plus
singletons, or k-means on raw similarity rows (when it differs materially) are not.
"""
import warnings
import numpy as np


def _ncut(W, labels_idx, k):
    d = W.sum(axis=1)
    P = np.zeros((W.shape[0], k))
    P[np.arange(W.shape[0]), labels_idx] = 1.0
    WP = W @ P
    vol = P.T @ d
    within = np.einsum("ij,ij->j", P, WP)
    if np.any(vol <= 0):
        return np.inf
    return float(np.sum((vol - within) / vol))


def _reference_labels(S, k):
    from sklearn.cluster import SpectralClustering

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return np.asarray(SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans",
                                                 random_state=42).fit_predict(S))
        except Exception:
            # fallback: normalised embedding + k-means (dense eigendecomposition)
            from sklearn.cluster import KMeans

            W = S.copy()
            np.fill_diagonal(W, 0.0)
            d = np.maximum(W.sum(axis=1), 1e-300)
            M = W / np.sqrt(d)[:, None] / np.sqrt(d)[None, :]
            _, V = np.linalg.eigh(M)
            U = V[:, -k:] / np.sqrt(d)[:, None]
            return KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(U)


def is_solution(problem, solution):
    try:
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = problem["n_clusters"]
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
            return False
        if isinstance(k, (bool, np.bool_)) or int(k) != k or k < 1:
            return False
        k = int(k)
        N = S.shape[0]
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        if "n_clusters" in solution and solution["n_clusters"] is not None:
            nc = solution["n_clusters"]
            if isinstance(nc, (bool, np.bool_)) or int(nc) != nc or int(nc) != k:
                return False
        lab = solution["labels"]
        if isinstance(lab, (str, bytes, dict)) or lab is None:
            return False
        lab = np.asarray(lab)
        if lab.ndim != 1 or lab.shape[0] != N or lab.dtype.kind not in "iu":
            return False
        uniq, idx = np.unique(lab, return_inverse=True)
        if k >= N:  # trivial case handled like the reference: every point its own cluster
            return bool(len(uniq) == N)
        if len(uniq) != k:
            return False
        W = (S + S.T) / 2.0
        np.fill_diagonal(W, 0.0)
        W = np.maximum(W, 0.0)
        ref = _reference_labels(S, k)
        _, ref_idx = np.unique(ref, return_inverse=True)
        kr = int(ref_idx.max()) + 1
        nref = _ncut(W, ref_idx, kr)
        rng = np.random.default_rng(12345)
        nshuf = float(np.mean([_ncut(W, rng.permutation(ref_idx), kr) for _ in range(5)]))
        ncut = _ncut(W, idx, k)
        if not np.isfinite(ncut) or not np.isfinite(nref):
            return False
        bound1 = 1.10 * nref + 1e-6
        bound2 = nref + 0.5 * max(nshuf - nref, 0.0) + 1e-6
        return bool(ncut <= min(bound1, bound2))
    except Exception:
        return False
