import numbers

import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        expected_clusters = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"], dtype=float)
        reported_clusters = solution["n_clusters"]
    except Exception:
        return False

    try:
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or labels.ndim != 1:
            return False
        if len(labels) != similarity.shape[0] or not np.isfinite(labels).all():
            return False
        if not np.array_equal(labels, np.floor(labels)):
            return False
        labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= expected_clusters) or np.unique(labels).size > expected_clusters:
            return False
        if reported_clusters is not None and (
            not isinstance(reported_clusters, numbers.Integral)
            or int(reported_clusters) != expected_clusters
        ):
            return False
        if expected_clusters < 1:
            return False
        if problem.get("true_labels") is not None:
            reference = np.asarray(problem["true_labels"], dtype=float)
            if reference.ndim != 1 or reference.shape[0] != similarity.shape[0]:
                return False
            if not np.array_equal(reference, np.floor(reference)):
                return False
            return adjusted_rand_score(reference, labels) >= 0.95
        if expected_clusters >= similarity.shape[0]:
            reference = np.arange(similarity.shape[0])
        else:
            model = SpectralClustering(
                n_clusters=expected_clusters,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            reference = model.fit_predict(similarity)
        return adjusted_rand_score(reference, labels) >= 0.95
    except Exception:
        return False
