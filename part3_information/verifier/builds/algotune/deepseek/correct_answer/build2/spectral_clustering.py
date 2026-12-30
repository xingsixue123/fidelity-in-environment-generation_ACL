import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n_clusters = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or n_clusters <= 0:
            return False
        n = similarity.shape[0]

        labels_raw = np.asarray(solution["labels"], dtype=float).reshape(-1)
        if labels_raw.size != n or not np.all(np.isfinite(labels_raw)):
            return False
        if np.any(labels_raw != np.floor(labels_raw)):
            return False
        labels = labels_raw.astype(np.int64)
        if np.any(labels < 0):
            return False
        used = np.unique(labels)
        expected_clusters = min(n_clusters, n)
        if used.size != expected_clusters:
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != n_clusters:
            return False

        if n_clusters >= n:
            reference = np.arange(n)
        elif n == 0:
            reference = np.array([], dtype=int)
        else:
            model = SpectralClustering(
                n_clusters=n_clusters,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            try:
                reference = model.fit_predict(similarity)
            except Exception:
                reference = np.zeros(n, dtype=int)

        if n == 0:
            return True
        return adjusted_rand_score(reference, labels) >= 0.8
    except Exception:
        return False
