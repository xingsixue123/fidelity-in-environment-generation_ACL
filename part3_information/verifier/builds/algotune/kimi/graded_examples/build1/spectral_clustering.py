import numbers
import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def is_solution(problem, solution) -> bool:
    try:
        labels_raw = solution["labels"]
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        n = similarity.shape[0]
        if not isinstance(labels_raw, (list, tuple, np.ndarray)) or len(labels_raw) != n:
            return False
        if any(isinstance(label, (bool, np.bool_)) or not isinstance(label, numbers.Integral) for label in labels_raw):
            return False
        labels = np.asarray(labels_raw, dtype=int)
        if labels.shape != (n,) or np.unique(labels).size != k:
            return False
        if "n_clusters" in solution and solution["n_clusters"] != k:
            return False
        if n == 0:
            return k == 0
        if k >= n:
            expected = np.arange(n)
        else:
            model = SpectralClustering(n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42)
            expected = model.fit_predict(similarity)
        ari = adjusted_rand_score(expected, labels)
        nmi = normalized_mutual_info_score(expected, labels)
        return bool(ari >= 0.5 or nmi >= 0.5)
    except Exception:
        return False
