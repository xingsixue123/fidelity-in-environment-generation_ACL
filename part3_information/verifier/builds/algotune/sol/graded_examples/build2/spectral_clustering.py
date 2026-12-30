import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        M = np.asarray(problem['similarity_matrix'], dtype=float)
        n = len(M)
        k = int(problem['n_clusters'])
        labels = np.asarray(solution['labels'])
        if labels.shape != (n,) or not np.issubdtype(labels.dtype, np.integer):
            return False
        if 'n_clusters' in solution and solution['n_clusters'] != k:
            return False
        if len(np.unique(labels)) != min(k, n):
            return False
        if k >= n:
            return True
        ref = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans', random_state=42).fit_predict(M)
        return bool(adjusted_rand_score(ref, labels) >= 0.55)
    except Exception:
        return False
