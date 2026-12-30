"""Validator for spectral_clustering."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from sklearn.cluster import SpectralClustering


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


def _normalized_cut(W0: np.ndarray, deg: np.ndarray, labels: np.ndarray) -> float:
    """Compute Normalized Cut on zero-diagonal non-negative symmetric similarity matrix W0."""
    total = 0.0
    for c in np.unique(labels):
        mask = labels == c
        vol = float(np.sum(deg[mask]))
        if vol <= 1e-12:
            # Isolated vertices contribute 0 cut
            continue
        # cut(C, V \ C) = vol(C) - sum_{i,j in C} W0[i, j]
        intra = float(np.sum(W0[np.ix_(mask, mask)]))
        cut = max(0.0, vol - intra)
        total += cut / vol
    return total


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "similarity_matrix" not in problem or "n_clusters" not in problem:
            return False
        if "labels" not in solution:
            return False

        W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
        k_raw = problem["n_clusters"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)

        if W.ndim != 2 or W.shape[0] != W.shape[1] or not np.all(np.isfinite(W)):
            return False
        if k < 1:
            return False
        n = W.shape[0]

        # Optional n_clusters field (mentioned in description.txt, omitted by reference solve())
        if "n_clusters" in solution:
            sc_k = solution["n_clusters"]
            if isinstance(sc_k, (bool, np.bool_)) or not isinstance(sc_k, (int, np.integer)):
                return False
            if int(sc_k) != k and int(sc_k) != min(k, n):
                return False

        labels = _parse_int_1d(solution["labels"], n)
        if labels is None:
            return False

        if n == 0:
            return True

        # Labels must be valid cluster indices in [0, k - 1]
        if np.any(labels < 0) or np.any(labels >= k):
            return False

        uniq_count = int(np.unique(labels).size)
        expected_clusters = min(k, n)
        if uniq_count != expected_clusters:
            return False

        if k == 1 or k >= n:
            return True

        # Symmetrize non-negative similarity matrix with zero diagonal for NCut evaluation
        W_clean = np.clip(0.5 * (W + W.T), 0.0, None)
        W0 = W_clean.copy()
        np.fill_diagonal(W0, 0.0)
        deg = np.sum(W0, axis=1)

        # Deterministic reference spectral clustering
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = SpectralClustering(
                n_clusters=k,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            ref_labels = model.fit_predict(W_clean)

        sol_nc = _normalized_cut(W0, deg, labels)
        ref_nc = _normalized_cut(W0, deg, ref_labels)

        # Normalized Cut upper bound: random clustering gives NCut ~ (k - 1).
        # Legitimate spectral clustering methods (different k-means seeds, discretize, cluster_qr)
        # achieve sol_nc <= ref_nc + 0.15 * max(k - 1 - ref_nc, 0), whereas random, giant+singletons,
        # and heavily corrupted clusterings sit much higher.
        allowed_nc = ref_nc + 0.15 * max(float(k - 1) - ref_nc, 0.0) + 1e-4
        if sol_nc > allowed_nc:
            return False

        return True
    except Exception:
        return False
