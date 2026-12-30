import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score

from _validator_utils import integer_vector, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("labels",)):
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n_clusters = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1]:
            return False
        n_samples = similarity.shape[0]
        labels = integer_vector(solution["labels"], n_samples)
        if labels is None or np.any(labels < 0) or np.any(labels >= n_clusters) or np.unique(labels).size != n_clusters:
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != n_clusters:
            return False
        if n_clusters >= n_samples:
            reference_labels = np.arange(n_samples)
        else:
            model = SpectralClustering(n_clusters=n_clusters, affinity="precomputed", assign_labels="kmeans", random_state=42)
            reference_labels = model.fit_predict(similarity)
        return adjusted_rand_score(reference_labels, labels) >= 0.99
    except Exception:
        return False

