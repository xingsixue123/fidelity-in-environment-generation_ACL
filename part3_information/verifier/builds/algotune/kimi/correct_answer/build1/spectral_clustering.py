import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if "n_clusters" in solution and solution["n_clusters"] != k:
            return False
        raw = np.asarray(solution["labels"])
        n = similarity.shape[0]
        if similarity.shape != (n, n) or raw.shape != (n,):
            return False
        if not np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_):
            return False
        labels = raw.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != k:
            return False
        if k >= n:
            expected = np.arange(n)
        else:
            model = SpectralClustering(n_clusters=k, affinity="precomputed",
                                       assign_labels="kmeans", random_state=42)
            expected = model.fit_predict(similarity)
        return bool(adjusted_rand_score(expected, labels) == 1.0)
    except Exception:
        return False
