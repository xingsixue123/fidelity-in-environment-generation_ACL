"""Validator for the spectral_clustering task."""

from __future__ import annotations

import warnings

import numpy as np
from sklearn.cluster import SpectralClustering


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


def _normalized_cut(W0: np.ndarray, labels: np.ndarray) -> float:
    """Compute Normalized Cut on zero-diagonal non-negative symmetric affinity matrix W0."""
    deg = np.sum(W0, axis=1)
    total = 0.0
    for c in np.unique(labels):
        mask = labels == c
        vol = float(np.sum(deg[mask]))
        if vol <= 1e-12:
            continue
        cut = float(np.sum(W0[np.ix_(mask, ~mask)]))
        total += cut / vol
    return total


def is_solution(problem, solution) -> bool:
    """Validate spectral clustering labels via cluster structure and Normalized Cut quality."""
    try:
        if not isinstance(problem, dict):
            return False
        if "similarity_matrix" not in problem or "n_clusters" not in problem:
            return False

        W = np.asarray(problem["similarity_matrix"], dtype=np.float64)
        if W.ndim != 2 or W.shape[0] != W.shape[1] or not np.all(np.isfinite(W)):
            return False
        n = W.shape[0]

        raw_k = problem["n_clusters"]
        if isinstance(raw_k, (bool, np.bool_)) or not isinstance(raw_k, (int, np.integer)):
            return False
        k = int(raw_k)
        if k < 1:
            return False

        if not isinstance(solution, dict) or "labels" not in solution:
            return False

        # Validate optional n_clusters key if provided by the solver (reference omits it).
        if "n_clusters" in solution:
            sol_k = solution["n_clusters"]
            if isinstance(sol_k, (bool, np.bool_)) or not isinstance(sol_k, (int, np.integer)):
                return False
            if int(sol_k) not in (k, min(k, n)):
                return False

        if n == 0:
            labels = _parse_int_1d(solution["labels"], 0)
            return labels is not None

        labels = _parse_int_1d(solution["labels"], n)
        if labels is None:
            return False

        # Edge case: k >= n -> every sample in its own distinct cluster.
        if k >= n:
            if np.any(labels < 0) or np.any(labels >= k):
                return False
            return bool(np.unique(labels).size == n)

        # Edge case: k == 1 -> all samples in one cluster (label 0).
        if k == 1:
            return bool(np.all(labels == 0))

        # 1. Valid label range [0, k - 1] and exact k non-empty clusters.
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if np.unique(labels).size != k:
            return False

        # 2. Compute Normalized Cut and Normalized Association Excess over random (k - 1).
        W_sym = np.clip(0.5 * (W + W.T), 0.0, None)
        W0 = W_sym.copy()
        np.fill_diagonal(W0, 0.0)

        # Trivial zero-edge graph: any k-cluster partition has zero cut.
        if float(np.sum(W0)) <= 1e-12:
            return True

        nc_cand = _normalized_cut(W0, labels)
        ex_cand = (k - 1.0) - nc_cand

        # 3. Deterministic reference SpectralClustering on similarity matrix.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ref_model = SpectralClustering(
                n_clusters=k,
                affinity="precomputed",
                assign_labels="kmeans",
                random_state=42,
            )
            ref_labels = np.asarray(ref_model.fit_predict(W_sym), dtype=np.int64)

        nc_ref = _normalized_cut(W0, ref_labels)
        ex_ref = (k - 1.0) - nc_ref

        # Guard near-disconnected / near-zero-cut instances strictly.
        if nc_ref < 1e-3:
            if nc_cand > max(0.05 * (k - 1.0), nc_ref * 10.0 + 0.02):
                return False

        # Require candidate to achieve at least 70% of reference's Normalized Association Excess.
        if ex_ref > 1e-4:
            if ex_cand < 0.70 * ex_ref:
                return False
        else:
            # Nearly uniform affinity matrix with no strong cut structure.
            if nc_cand > nc_ref + 0.05 * (k - 1.0) + 1e-2:
                return False

        return True
    except Exception:
        return False
