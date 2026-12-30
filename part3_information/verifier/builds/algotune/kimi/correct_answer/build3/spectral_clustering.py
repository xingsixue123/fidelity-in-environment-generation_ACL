import numbers
import numpy as np
from sklearn.cluster import SpectralClustering


def _normalized_cut(similarity, labels, count):
    total = 0.0
    for cluster in range(count):
        mask = labels == cluster
        volume = float(np.sum(similarity[mask, :]))
        internal = float(np.sum(similarity[np.ix_(mask, mask)]))
        cut = max(0.0, volume - internal)
        if volume > 0.0:
            total += cut / volume
        elif cut > 0.0:
            return float("inf")
    return total


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        count = int(problem["n_clusters"])
        raw_labels = np.asarray(solution["labels"], dtype=object)
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or raw_labels.shape != (len(similarity),):
            return False
        if not np.all(np.isfinite(similarity)):
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != count:
            return False
        labels = []
        for value in raw_labels:
            if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                return False
            labels.append(int(value))
        if any(label < 0 or label >= count for label in labels) or set(labels) != set(range(count)):
            return False
        labels_array = np.asarray(labels, dtype=int)
        reference_labels = SpectralClustering(n_clusters=count, affinity="precomputed", assign_labels="kmeans", random_state=42).fit_predict(similarity)
        candidate_cost = _normalized_cut(similarity, labels_array, count)
        reference_cost = _normalized_cut(similarity, np.asarray(reference_labels, dtype=int), count)
        return bool(candidate_cost <= reference_cost + 2e-2 * max(1.0, abs(reference_cost)))
    except Exception:
        return False
