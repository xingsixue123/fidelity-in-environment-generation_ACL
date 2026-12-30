import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        clusters = int(problem["n_clusters"])
        declared = solution["n_clusters"]
        if isinstance(declared, (bool, np.bool_)) or not isinstance(declared, (int, np.integer)):
            return False
        if int(declared) != clusters:
            return False
        labels_raw = np.asarray(solution["labels"])
        if labels_raw.shape != (len(similarity),):
            return False
        if not np.issubdtype(labels_raw.dtype, np.integer) or labels_raw.dtype == np.dtype(bool):
            return False
        labels = labels_raw.astype(np.int64, copy=False)
        if np.any(labels < 0) or np.any(labels >= clusters) or len(np.unique(labels)) != clusters:
            return False
        if clusters >= len(similarity):
            expected = np.arange(len(similarity))
        else:
            model = SpectralClustering(
                n_clusters=clusters,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            expected = model.fit_predict(similarity)
        return bool(adjusted_rand_score(labels, expected) >= 1.0 - 1e-12)
    except Exception:
        return False
