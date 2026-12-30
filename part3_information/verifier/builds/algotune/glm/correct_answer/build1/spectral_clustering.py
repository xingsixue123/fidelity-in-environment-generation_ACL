import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = problem["n_clusters"]
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or not np.all(np.isfinite(similarity)):
            return False
        if isinstance(k, bool) or int(k) != k or not 1 <= int(k) <= len(similarity):
            return False
        k = int(k)
        labels = np.asarray(solution["labels"])
        if labels.ndim != 1 or len(labels) != len(similarity) or solution.get("n_clusters") != k:
            return False
        if np.any(labels != np.floor(labels)) or np.any(labels < 0) or np.any(labels >= k):
            return False
        labels = labels.astype(int)
        if len(np.unique(labels)) != k:
            return False
        if k >= len(similarity):
            reference = np.arange(len(similarity))
        else:
            model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42)
            reference = model.fit_predict(similarity)
        return float(adjusted_rand_score(reference, labels)) >= 0.8
    except Exception:
        return False
