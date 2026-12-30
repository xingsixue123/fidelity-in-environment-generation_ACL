"""Validator for kd_tree."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.spatial.distance import cdist


def _parse_int_2d(obj: Any, expected_shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.int64)
    if not np.issubdtype(arr.dtype, np.integer):
        return None
    if isinstance(obj, (list, tuple)):
        for row in obj:
            if not isinstance(row, (list, tuple, np.ndarray)):
                return None
            if isinstance(row, (list, tuple)):
                for val in row:
                    if isinstance(val, (bool, np.bool_)):
                        return None
    return arr.astype(np.int64, copy=False)


def _parse_real_2d(obj: Any, expected_shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        for row in obj:
            if not isinstance(row, (list, tuple, np.ndarray)):
                return None
            if isinstance(row, (list, tuple)):
                for val in row:
                    if isinstance(val, (bool, np.bool_)):
                        return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _validate_knn_block(
    points: np.ndarray,
    queries: np.ndarray,
    indices: np.ndarray,
    distances: np.ndarray,
    k_eff: int,
    coord_scale_sq: float,
) -> bool:
    n_points = points.shape[0]
    n_queries = queries.shape[0]
    if n_queries == 0 or k_eff == 0:
        return True

    # 1. Indices in range [0, n_points - 1] and distinct within each query row
    if np.any(indices < 0) or np.any(indices >= n_points):
        return False
    if k_eff > 1:
        sorted_idx = np.sort(indices, axis=1)
        if np.any(sorted_idx[:, 1:] == sorted_idx[:, :-1]):
            return False

    # 2. Distances non-negative (allowing tiny float32 cancellation like -1e-7 from faiss)
    dist_atol = 1e-5 * max(1.0, coord_scale_sq)
    if np.any(distances < -dist_atol):
        return False

    # 3. Distances sorted ascending within each query row
    if k_eff > 1:
        diffs = np.diff(distances, axis=1)
        row_tol = 1e-4 * np.maximum(np.abs(distances[:, :-1]), np.abs(distances[:, 1:])) + dist_atol
        if np.any(diffs < -row_tol):
            return False

    # 4. Exact float64 squared and L2 distances for the returned indices
    # Chunk to bound peak memory when n_queries * k_eff * dim is large
    returned_sq = np.empty((n_queries, k_eff), dtype=np.float64)
    chunk_q = 256
    for start in range(0, n_queries, chunk_q):
        end = min(start + chunk_q, n_queries)
        diff = points[indices[start:end]] - queries[start:end, None, :]
        returned_sq[start:end] = np.sum(diff * diff, axis=-1)
    returned_l2 = np.sqrt(np.maximum(returned_sq, 0.0))

    # Accept consistent squared L2 (as returned by reference faiss.IndexFlatL2)
    # OR consistent Euclidean L2 (as stated in description.txt), never a mix.
    l2_atol = 1e-5 * max(1.0, np.sqrt(coord_scale_sq))
    matches_sq = bool(np.allclose(distances, returned_sq, rtol=1e-4, atol=dist_atol))
    matches_l2 = bool(np.allclose(distances, returned_l2, rtol=1e-4, atol=l2_atol))
    if not (matches_sq or matches_l2):
        return False

    # 5. True k-NN optimality (exact cancellation-free cdist; allows ties and float32 near-ties)
    for start in range(0, n_queries, chunk_q):
        end = min(start + chunk_q, n_queries)
        sq_all = cdist(queries[start:end], points, metric="sqeuclidean")
        if k_eff < n_points:
            part = np.partition(sq_all, k_eff - 1, axis=1)[:, :k_eff]
        else:
            part = sq_all
        true_k_sq = np.sort(part, axis=1)

        ret_chunk = returned_sq[start:end]
        opt_tol = 1e-4 * true_k_sq + 1e-5 * max(1.0, coord_scale_sq)
        if np.any(ret_chunk > true_k_sq + opt_tol):
            return False

    return True


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("points", "queries", "k"):
            if key not in problem:
                return False
        if "indices" not in solution or "distances" not in solution:
            return False

        points = np.asarray(problem["points"], dtype=np.float64)
        queries = np.asarray(problem["queries"], dtype=np.float64)
        k_raw = problem["k"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if k < 0:
            return False

        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not (np.all(np.isfinite(points)) and np.all(np.isfinite(queries))):
            return False

        n_points, dim = points.shape
        n_queries = queries.shape[0]
        k_eff = min(k, n_points)

        indices = _parse_int_2d(solution["indices"], (n_queries, k_eff))
        if indices is None:
            return False
        distances = _parse_real_2d(solution["distances"], (n_queries, k_eff))
        if distances is None:
            return False

        if points.size > 0:
            centered = points - np.mean(points, axis=0, keepdims=True)
            coord_scale_sq = float(np.mean(centered * centered) * dim)
        else:
            coord_scale_sq = 1.0
        if not _validate_knn_block(points, queries, indices, distances, k_eff, coord_scale_sq):
            return False

        # If optional boundary results are provided (hypercube_shell), validate them too
        if "boundary_indices" in solution or "boundary_distances" in solution:
            if "boundary_indices" not in solution or "boundary_distances" not in solution:
                return False
            bqs = []
            for d in range(dim):
                q0 = np.zeros(dim, dtype=np.float64)
                q0[d] = 0.0
                q1 = np.ones(dim, dtype=np.float64)
                q1[d] = 1.0
                bqs.extend([q0, q1])
            bqs_arr = np.stack(bqs, axis=0) if bqs else np.empty((0, dim), dtype=np.float64)
            b_idx = _parse_int_2d(solution["boundary_indices"], (bqs_arr.shape[0], k_eff))
            b_dist = _parse_real_2d(solution["boundary_distances"], (bqs_arr.shape[0], k_eff))
            if b_idx is None or b_dist is None:
                return False
            if not _validate_knn_block(points, bqs_arr, b_idx, b_dist, k_eff, coord_scale_sq):
                return False

        return True
    except Exception:
        return False
