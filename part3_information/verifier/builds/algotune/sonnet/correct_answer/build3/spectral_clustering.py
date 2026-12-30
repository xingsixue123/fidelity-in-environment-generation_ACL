"""Validator for spectral_clustering.

The problem contains only the similarity matrix and n_clusters (the ground-truth labels mentioned in the description are
NOT part of the problem), so quality is judged on the similarity graph:
  * solution must have 'labels' (one integer per sample) and use exactly n_clusters distinct labels (n_samples distinct
    labels if n_clusters >= n_samples, as the reference does); the 'n_clusters' key listed in the description is
    optional (the task's own reference solve omits it) but, if present, must equal the problem's n_clusters;
  * normalized cut  Ncut = sum_c cut(C, V\\C) / vol(C)  (similarity graph without self-loops) must be <= 1.15 * the
    best Ncut among reference spectral clusterings (sklearn SpectralClustering(precomputed, kmeans, random_state=42) as in
    the task, plus Ng-Jordan-Weiss and Shi-Malik embeddings + k-means) + 1e-6  -- on graphs with k connected components
    this forces the partition into the components;
  * unless the partition is at least as good as all references, it must also agree with at least one reference
    (Adjusted Rand Index >= 0.3), which rejects arbitrary/random labellings on unstructured instances."""
import warnings
import numpy as np


def _ncut(W, deg, lab):
    labs, inv = np.unique(lab, return_inverse=True)
    c = len(labs)
    onehot = np.zeros((len(lab), c))
    onehot[np.arange(len(lab)), inv] = 1.0
    vol = onehot.T @ deg
    inside = np.einsum('ij,ij->j', onehot, W @ onehot)       # sum of within-cluster weights (both directions)
    cut = vol - inside
    ok = vol > 0
    return float(np.sum(cut[ok] / vol[ok]))


def is_solution(problem, solution) -> bool:
    try:
        from sklearn.cluster import SpectralClustering, KMeans
        from sklearn.metrics import adjusted_rand_score
        from scipy.linalg import eigh
        S = np.asarray(problem['similarity_matrix'], dtype=np.float64)
        k = int(problem['n_clusters'])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or not np.all(np.isfinite(S)):
            return False
        N = S.shape[0]
        if not isinstance(solution, dict) or 'labels' not in solution:
            return False
        if 'n_clusters' in solution:
            nc = solution['n_clusters']
            if isinstance(nc, bool) or not isinstance(nc, (int, np.integer, float, np.floating)):
                return False
            if float(nc) != float(k):
                return False
        lab = np.asarray(solution['labels'])
        if lab.shape != (N,) or lab.dtype.kind not in 'iuf':
            return False
        if lab.dtype.kind == 'f':
            if not np.all(np.isfinite(lab)) or np.any(lab != np.round(lab)):
                return False
        lab = lab.astype(np.int64)
        if N == 0:
            return True
        n_lab = len(np.unique(lab))
        if k >= N:
            return n_lab == N
        if n_lab != k:
            return False
        if k == 1:
            return True
        W = S.copy()
        np.fill_diagonal(W, 0.0)
        deg = W.sum(axis=1)
        nc_sol = _ncut(W, deg, lab)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            refs = []
            refs.append(SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans',
                                           random_state=42).fit_predict(S))
            d = np.where(deg > 0, deg, 1.0)
            M = W / np.sqrt(d)[:, None] / np.sqrt(d)[None, :]
            M = 0.5 * (M + M.T)
            _, V = eigh(M, subset_by_index=[N - k, N - 1])
            U = V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
            refs.append(KMeans(n_clusters=k, n_init=3, random_state=0).fit_predict(U))
            U2 = V / np.sqrt(d)[:, None]
            refs.append(KMeans(n_clusters=k, n_init=3, random_state=0).fit_predict(U2))
        best = min(_ncut(W, deg, r) for r in refs)
        if nc_sol > 1.15 * best + 1e-6:
            return False
        if nc_sol <= best + 1e-9:
            return True
        return bool(max(adjusted_rand_score(r, lab) for r in refs) >= 0.3)
    except Exception:
        return False
