import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n_clusters = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"])
        n = similarity.shape[0]
        if similarity.ndim != 2 or similarity.shape != (n, n) or labels.shape != (n,) or labels.dtype.kind not in "iu":
            return False
        if np.any(labels < 0) or np.any(labels >= n_clusters):
            return False
        if n_clusters >= n:
            return np.array_equal(labels, np.arange(n))
        if len(np.unique(labels)) != n_clusters:
            return False
        reference = SpectralClustering(n_clusters=n_clusters, affinity="precomputed", assign_labels="kmeans", random_state=42).fit_predict(similarity)
        return adjusted_rand_score(reference, labels) >= 0.95
    except Exception:
        return False
