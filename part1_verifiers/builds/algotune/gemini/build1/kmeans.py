"""Validator for the kmeans task."""

from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans


def _parse_int_1d(obj, length: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if np.issubdtype(obj.dtype, np.integer):
            return obj.astype(np.int64, copy=False)
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                    return None
                vals.append(int(v))
            return np.array(vals, dtype=np.int64)
        return None

    if len(obj) != length:
        return None
    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        vals.append(int(v))
    return np.array(vals, dtype=np.int64)


def is_solution(problem, solution) -> bool:
    """Validate K-Means cluster assignments: valid k clusters, Lloyd local optimality, WCSS quality."""
    try:
        if not isinstance(problem, dict) or "X" not in problem or "k" not in problem:
            return False
        X = np.asarray(problem["X"], dtype=np.float64)
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        n, d = X.shape
        raw_k = problem["k"]
        if isinstance(raw_k, (bool, np.bool_)) or not isinstance(raw_k, (int, np.integer)):
            return False
        k = int(raw_k)
        if k < 0:
            return False

        if n == 0:
            labels = _parse_int_1d(solution, 0)
            return labels is not None
        if k == 0 or d == 0:
            return False

        labels = _parse_int_1d(solution, n)
        if labels is None:
            return False

        # 1. Labels must be in [0, k - 1].
        if np.any(labels < 0) or np.any(labels >= k):
            return False

        # 2. Number of non-empty clusters must match min(k, number of distinct points).
        unique_labels, inverse = np.unique(labels, return_inverse=True)
        n_used = unique_labels.size
        n_distinct = len(np.unique(X, axis=0))
        expected_clusters = min(k, n_distinct)
        if n_used < expected_clusters:
            return False

        # 3. Compute cluster centroids and candidate WCSS.
        centroids = np.zeros((n_used, d), dtype=np.float64)
        counts = np.bincount(inverse, minlength=n_used).astype(np.float64)
        np.add.at(centroids, inverse, X)
        centroids /= counts[:, np.newaxis]

        diff_assigned = X - centroids[inverse]
        cand_wcss = float(np.sum(diff_assigned * diff_assigned))

        if expected_clusters <= 1 or cand_wcss <= 1e-12:
            # Trivial single cluster or exact zero-cost clustering.
            return True

        # 4. Local optimality (Voronoi condition): reassigning each point to its nearest
        #    centroid should not meaningfully reduce WCSS (rejects random/unconverged solutions).
        x_norm_sq = np.sum(X * X, axis=1, keepdims=True)
        c_norm_sq = np.sum(centroids * centroids, axis=1, keepdims=True).T
        dist_sq = x_norm_sq + c_norm_sq - 2.0 * (X @ centroids.T)
        np.maximum(dist_sq, 0.0, out=dist_sq)
        min_reassign_wcss = float(np.sum(np.min(dist_sq, axis=1)))
        if (cand_wcss - min_reassign_wcss) > 1e-3 * max(1.0, cand_wcss):
            return False

        # 5. Global WCSS quality against deterministic multi-start k-means++ reference.
        ref_model = KMeans(n_clusters=expected_clusters, n_init=3, random_state=42)
        ref_model.fit(X)
        ref_wcss = float(ref_model.inertia_)

        if cand_wcss > 1.10 * ref_wcss + 1e-6:
            return False

        return True
    except Exception:
        return False
