"""Validator for spectral_clustering: cluster labels for a similarity matrix.

The problem contains only the similarity matrix and n_clusters (no ground truth labels; the description mentions
"true_labels" but the generator does not return them), so correctness is judged against sklearn's
SpectralClustering (the reference, random_state=42, plus two further seeds to measure how reproducible the
spectral result is) and by the quantity spectral clustering optimises, the normalised cut
        Ncut(labels) = sum_c cut(C_c, rest) / vol(C_c).
Accepted iff
  * labels: N integers with exactly n_clusters distinct values (all clusters non-empty); if the optional key
    'n_clusters' is given (the reference returns labels only) it must equal n_clusters;
  * if the spectral result is reproducible (the three sklearn runs agree, ARI >= 0.95): the partition agrees with the
    reference partition (adjusted Rand index >= 0.9), or has a strictly smaller normalised cut than all reference
    runs (a better partition; a mere "equally good" cut is not enough because on unstructured graphs a noisy
    partition has practically the same cut as the spectral one);
  * otherwise (several equally good local optima / degenerate similarity graphs, e.g. more connected components than
    clusters): Ncut <= max(Ncut(reference)*(1+1e-6), 1.05*min Ncut(reference runs) + 0.01).
Degenerate answers (random labels, wrong number of clusters, label noise) fail both tests."""
import warnings
import numpy as np


def _ncut(W, d, lab, k):
    H = np.zeros((W.shape[0], k))
    H[np.arange(W.shape[0]), lab] = 1.0
    vol = H.T @ d
    assoc = np.einsum('ik,ik->k', H, W @ H)
    if np.any(vol <= 0):
        return np.inf
    return float(np.sum((vol - assoc) / vol))


def is_solution(problem, solution):
    try:
        W = np.asarray(problem['similarity_matrix'], dtype=np.float64)
        k = int(problem['n_clusters'])
        if W.ndim != 2 or W.shape[0] != W.shape[1] or not np.all(np.isfinite(W)):
            return False
        N = W.shape[0]
        if not isinstance(solution, dict) or 'labels' not in solution:
            return False
        lab = np.asarray(solution['labels'])
        if lab.ndim != 1 or lab.shape[0] != N or lab.dtype.kind not in 'iu':
            return False
        if 'n_clusters' in solution:
            nc = solution['n_clusters']
            if isinstance(nc, (bool, np.bool_)) or not isinstance(nc, (int, np.integer)) or int(nc) != k:
                return False
        uniq, inv = np.unique(lab, return_inverse=True)
        if len(uniq) != k:
            return False
        W = (W + W.T) / 2.0
        d = W.sum(axis=1)
        sol_cut = _ncut(W, d, inv, k)
        if not np.isfinite(sol_cut):
            return False
        if k >= N:
            return True   # trivial case (every point its own cluster): the reference returns arange(N)
        from sklearn.cluster import SpectralClustering
        from sklearn.metrics import adjusted_rand_score
        cuts, runs = [], []
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            for rs in (42, 0, 1):
                lr = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans',
                                        random_state=rs).fit_predict(W)
                u2, i2 = np.unique(lr, return_inverse=True)
                runs.append(i2)
                cuts.append(_ncut(W, d, i2, len(u2)) if len(u2) == k else np.inf)
        ref_cut, best = cuts[0], min(cuts)
        stable = all(adjusted_rand_score(runs[0], r) >= 0.95 for r in runs[1:])
        if stable:
            if adjusted_rand_score(runs[0], inv) >= 0.9:
                return True
            return bool(sol_cut < best * (1.0 - 1e-6))
        thr = 1.05 * best + 0.01
        if np.isfinite(ref_cut):
            thr = max(thr, ref_cut * (1.0 + 1e-6) + 1e-12)
        return bool(sol_cut <= thr)
    except Exception:
        return False
