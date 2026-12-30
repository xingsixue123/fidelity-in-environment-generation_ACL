import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        clusters = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or len(labels) != len(similarity):
            return False
        if not np.issubdtype(labels.dtype, np.integer) or len(np.unique(labels)) != clusters:
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != clusters:
            return False
        model = SpectralClustering(n_clusters=clusters, affinity="precomputed", assign_labels="kmeans", random_state=42)
        reference = model.fit_predict(similarity)
        return float(adjusted_rand_score(reference, labels)) >= 0.90
    except Exception:
        return False
