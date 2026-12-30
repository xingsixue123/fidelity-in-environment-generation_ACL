"""Validator for kmeans."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from sklearn.cluster import KMeans


def _parse_int_1d(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 1 or arr.shape[0] != expected_len:
        return None
    if expected_len == 0:
        return np.empty(0, dtype=np.int64)
    if not np.issubdtype(arr.dtype, np.integer):
        return None
    if isinstance(obj, (list, tuple)):
        if any(isinstance(v, (bool, np.bool_)) for v in obj):
            return None
    return arr.astype(np.int64, copy=False)


def _compute_wcss_and_voronoi(X: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    """Return (wcss, reassigned_wcss) given data X (n, d) and integer labels."""
    uniq, inv = np.unique(labels, return_inverse=True)
    m = uniq.size
    counts = np.bincount(inv, minlength=m).astype(np.float64)
    d = X.shape[1]
    centroids = np.zeros((m, d), dtype=np.float64)
    np.add.at(centroids, inv, X)
    centroids /= counts[:, None]

    diff = X - centroids[inv]
    wcss = float(np.sum(diff * diff))

    # Compute exact distance squared to nearest centroid (chunked for memory safety)
    n = X.shape[0]
    c_norm2 = np.sum(centroids * centroids, axis=1)
    reassigned = 0.0
    chunk = 1024
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        xc = X[start:end]
        # Exact squared distances without cancellation via broadcasting when m is modest
        if m <= 256:
            d2 = np.sum((xc[:, None, :] - centroids[None, :, :]) ** 2, axis=-1)
        else:
            x_norm2 = np.sum(xc * xc, axis=1, keepdims=True)
            d2 = np.maximum(x_norm2 + c_norm2[None, :] - 2.0 * (xc @ centroids.T), 0.0)
        reassigned += float(np.sum(np.min(d2, axis=1)))

    return wcss, reassigned


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "k" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        k_raw = problem["k"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False

        n = X.shape[0]
        labels = _parse_int_1d(solution, n)
        if labels is None:
            return False

        if n == 0:
            return True

        # Every label must be in [0, k - 1]
        if np.any(labels < 0) or np.any(labels >= k):
            return False

        n_unique_pts = int(np.unique(X, axis=0).shape[0])
        expected_clusters = min(k, n_unique_pts)
        n_used = int(np.unique(labels).size)
        if n_used < expected_clusters:
            return False

        sol_wcss, reassigned_wcss = _compute_wcss_and_voronoi(X, labels)

        # If k >= number of distinct points, optimal WCSS is 0
        if k >= n_unique_pts:
            scale = max(1.0, float(np.sum((X - X.mean(axis=0)) ** 2)))
            return bool(sol_wcss <= 1e-6 * scale)

        # Local Voronoi optimality check: converged k-means should not drop WCSS noticeably
        # on a single nearest-centroid reassignment step (rejects unconverged / corrupted labels)
        if sol_wcss > 1e-12:
            voronoi_drop = (sol_wcss - reassigned_wcss) / sol_wcss
            if voronoi_drop > 0.005:
                return False

        # Deterministic reference k-means WCSS
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ref_model = KMeans(n_clusters=k, random_state=42, n_init=3)
            ref_labels = ref_model.fit_predict(X)
        ref_wcss, _ = _compute_wcss_and_voronoi(X, ref_labels)

        # Allow modest slack for different valid k-means++ local minima (reference solve() uses n_init=1)
        if sol_wcss > 1.18 * ref_wcss + 1e-6 * max(1.0, ref_wcss):
            return False

        return True
    except Exception:
        return False
