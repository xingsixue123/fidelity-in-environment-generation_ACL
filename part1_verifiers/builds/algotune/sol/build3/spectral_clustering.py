import numpy as np
from sklearn.cluster import SpectralClustering


def is_solution(problem, solution) -> bool:
    try:
        W = np.asarray(problem['similarity_matrix'], dtype=float)
        n = len(W)
        k = int(problem['n_clusters'])
        labels = np.asarray(solution['labels'])
        if 'n_clusters' in solution and solution['n_clusters'] != k:
            return False
        if labels.shape != (n,) or labels.dtype.kind not in 'iu' or np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
            return False
        def score(lab):
            deg = W.sum(axis=1)
            return sum(W[np.ix_(lab == j, lab != j)].sum() / max(deg[lab == j].sum(), 1e-12) for j in range(k))
        reference = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans', random_state=42).fit_predict(W)
        return bool(score(labels) <= max(score(reference)*1.25, score(reference)+.02))
    except Exception:
        return False
