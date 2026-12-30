import math
import warnings

import numpy as np
from sklearn.cluster import SpectralClustering


def _reference_labels(similarity, n_clusters):
    n = len(similarity)
    if n_clusters >= n:
        return np.arange(n, dtype=int)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            model = SpectralClustering(
                n_clusters=n_clusters,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            return np.asarray(model.fit_predict(similarity), dtype=int)
        except Exception:
            return np.zeros(n, dtype=int)


def _normalized_cut(similarity, labels):
    total = 0.0
    for cluster in np.unique(labels):
        mask = labels == cluster
        volume = float(similarity[mask, :].sum())
        if volume <= 0:
            continue
        internal = float(similarity[np.ix_(mask, mask)].sum())
        total += max(0.0, volume - internal) / volume
    return total


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        n_clusters = int(problem["n_clusters"])
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1]:
            return False
        if not np.all(np.isfinite(similarity)) or n_clusters < 1:
            return False
        n = len(similarity)
        if "n_clusters" in solution:
            reported = solution["n_clusters"]
            if not isinstance(reported, (int, float, np.integer, np.floating)):
                return False
            if not math.isfinite(float(reported)) or int(reported) != float(reported):
                return False
            if int(reported) != n_clusters:
                return False

        raw = np.asarray(solution.get("labels"))
        if raw.ndim != 1 or raw.shape[0] != n or raw.dtype.kind not in "iuf":
            return False
        floats = raw.astype(float)
        if not np.all(np.isfinite(floats)):
            return False
        labels = np.rint(floats).astype(np.int64)
        if not np.allclose(floats, labels, rtol=0.0, atol=1e-8):
            return False
        unique_count = len(np.unique(labels))
        if n_clusters >= n:
            if unique_count != n:
                return False
        elif unique_count != n_clusters:
            return False

        reference = _reference_labels(similarity, n_clusters)
        reference_cut = _normalized_cut(similarity, reference)
        candidate_cut = _normalized_cut(similarity, labels)
        if not math.isfinite(candidate_cut):
            return False
        return candidate_cut <= reference_cut * 1.01 + 1e-9
    except Exception:
        return False
