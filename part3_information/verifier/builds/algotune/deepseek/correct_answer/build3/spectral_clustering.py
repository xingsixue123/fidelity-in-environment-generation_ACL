import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        S = np.asarray(problem['similarity_matrix'], dtype=float)
        k = int(problem['n_clusters'])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
            return False
        if not np.all(np.isfinite(S)):
            return False
        n = S.shape[0]
        if n == 0:
            return False
        raw = solution['labels']
        labels = np.asarray(raw)
        if labels.ndim != 1 or labels.size != n:
            return False
        if labels.dtype == bool or not np.all(np.isfinite(labels.astype(float))):
            return False
        li = labels.astype(np.int64)
        if np.max(np.abs(labels.astype(float) - li)) > 1e-9:
            return False
        distinct = len(set(li.tolist()))
        if k >= n:
            return distinct == n
        if distinct != k:
            return False
        labels = li
        if k >= n:
            ref = np.arange(n)
        else:
            try:
                ref = SpectralClustering(n_clusters=k, affinity='precomputed',
                                         assign_labels='kmeans', random_state=42).fit_predict(S)
            except Exception:
                return False
        return adjusted_rand_score(ref, labels) >= 0.9
    except Exception:
        return False
