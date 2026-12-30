import numpy as np
from sklearn.cluster import SpectralClustering


def _ncut(similarity, labels):
    labels = np.asarray(labels)
    degree = similarity.sum(axis=1)
    total = 0.0
    for c in np.unique(labels):
        mask = labels == c
        volume = float(degree[mask].sum())
        if volume <= 0:
            return float("inf")
        cut = float(similarity[np.ix_(mask, ~mask)].sum())
        total += cut / volume
    return total


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1]:
            return False
        if not np.all(np.isfinite(similarity)) or k <= 0:
            return False
        n = similarity.shape[0]
        if n == 0:
            return False
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        if "n_clusters" in solution:
            try:
                if int(solution["n_clusters"]) != k:
                    return False
            except Exception:
                return False
        raw = np.asarray(solution["labels"])
        if raw.ndim != 1 or raw.shape[0] != n:
            return False
        as_float = np.asarray(raw, dtype=float)
        if not np.all(np.isfinite(as_float)) or np.any(np.abs(as_float - np.round(as_float)) > 1e-9):
            return False
        labels = np.round(as_float).astype(int)
        expected_clusters = min(k, n)
        if np.unique(labels).size != expected_clusters:
            return False
        value = _ncut(similarity, labels)
        if k >= n:
            reference_labels = np.arange(n)
        else:
            reference_labels = SpectralClustering(
                n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42
            ).fit_predict(similarity)
        reference = _ncut(similarity, reference_labels)
        if not np.isfinite(reference):
            return False
        return value <= reference * 1.10 + 1e-3
    except Exception:
        return False
