"""Validator for the kd_tree task."""

from __future__ import annotations

import numpy as np


def _parse_int_2d(obj, shape: tuple[int, int]) -> np.ndarray | None:
    nq, k = shape
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.shape != shape:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if np.issubdtype(obj.dtype, np.integer):
            return obj.astype(np.int64, copy=False)
        if obj.dtype == object:
            out = np.empty(shape, dtype=np.int64)
            for i in range(nq):
                for j in range(k):
                    v = obj[i, j]
                    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                        return None
                    out[i, j] = int(v)
            return out
        return None

    if len(obj) != nq:
        return None
    out = np.empty(shape, dtype=np.int64)
    for i, row in enumerate(obj):
        if not isinstance(row, (list, tuple, np.ndarray)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.shape[0] != k or row.dtype == np.bool_:
                return None
            if np.issubdtype(row.dtype, np.integer):
                out[i] = row
                continue
            vals = row.tolist()
        else:
            if len(row) != k:
                return None
            vals = row
        for j, v in enumerate(vals):
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            out[i, j] = int(v)
    return out


def _parse_float_2d(obj, shape: tuple[int, int]) -> np.ndarray | None:
    nq, k = shape
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.shape != shape:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or np.iscomplexobj(obj):
            return None
        if np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer):
            arr = obj.astype(np.float64, copy=False)
            return arr if np.all(np.isfinite(arr)) else None
        if obj.dtype == object:
            out = np.empty(shape, dtype=np.float64)
            for i in range(nq):
                for j in range(k):
                    v = obj[i, j]
                    if isinstance(v, (bool, np.bool_)) or not isinstance(
                        v, (int, float, np.integer, np.floating)
                    ):
                        return None
                    fv = float(v)
                    if not np.isfinite(fv):
                        return None
                    out[i, j] = fv
            return out
        return None

    if len(obj) != nq:
        return None
    out = np.empty(shape, dtype=np.float64)
    for i, row in enumerate(obj):
        if not isinstance(row, (list, tuple, np.ndarray)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.shape[0] != k or row.dtype == np.bool_ or np.iscomplexobj(row):
                return None
            if np.issubdtype(row.dtype, np.floating) or np.issubdtype(row.dtype, np.integer):
                arr = row.astype(np.float64, copy=False)
                if not np.all(np.isfinite(arr)):
                    return None
                out[i] = arr
                continue
            vals = row.tolist()
        else:
            if len(row) != k:
                return None
            vals = row
        for j, v in enumerate(vals):
            if isinstance(v, (bool, np.bool_)) or not isinstance(
                v, (int, float, np.integer, np.floating)
            ):
                return None
            fv = float(v)
            if not np.isfinite(fv):
                return None
            out[i, j] = fv
    return out


def is_solution(problem, solution) -> bool:
    """Validate exact k-NN indices and consistent Euclidean (L2 or squared L2) distances."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("points", "queries", "k"):
            if key not in problem:
                return False

        points = np.asarray(problem["points"], dtype=np.float64)
        queries = np.asarray(problem["queries"], dtype=np.float64)
        if points.ndim != 2 or queries.ndim != 2:
            return False
        if points.shape[1] != queries.shape[1]:
            return False
        if not (np.all(np.isfinite(points)) and np.all(np.isfinite(queries))):
            return False

        raw_k = problem["k"]
        if isinstance(raw_k, (bool, np.bool_)) or not isinstance(raw_k, (int, np.integer)):
            return False
        k = int(raw_k)
        n_points = points.shape[0]
        n_queries = queries.shape[0]
        if k < 0:
            return False
        k_eff = min(k, n_points)

        if not isinstance(solution, dict):
            return False
        if "indices" not in solution or "distances" not in solution:
            return False

        if n_queries == 0 or k_eff == 0:
            idx = _parse_int_2d(solution["indices"], (n_queries, k_eff))
            dist = _parse_float_2d(solution["distances"], (n_queries, k_eff))
            return bool(idx is not None and dist is not None)

        indices = _parse_int_2d(solution["indices"], (n_queries, k_eff))
        distances = _parse_float_2d(solution["distances"], (n_queries, k_eff))
        if indices is None or distances is None:
            return False

        # 1. Indices in range [0, n_points - 1] and distinct within each query.
        if np.any(indices < 0) or np.any(indices >= n_points):
            return False
        if k_eff > 1:
            sorted_idx = np.sort(indices, axis=1)
            if np.any(sorted_idx[:, 1:] == sorted_idx[:, :-1]):
                return False

        # Scale absolute tolerance to coordinate magnitude so tiny point sets cannot be gamed.
        pts_norm_sq = np.sum(points * points, axis=1)  # (n_points,)
        q_all_norm_sq = np.sum(queries * queries, axis=1)
        coord_scale_sq = max(float(np.max(pts_norm_sq)), float(np.max(q_all_norm_sq)))
        atol_sq = 1e-5 * coord_scale_sq + 1e-12
        atol_l2 = 1e-5 * float(np.sqrt(coord_scale_sq)) + 1e-12

        # 2. Reported distances non-negative (tiny negative tolerance for float32 cancellation)
        #    and sorted in ascending order per query.
        if np.any(distances < -max(atol_sq, atol_l2)):
            return False
        if k_eff > 1:
            row_scale = np.abs(distances[:, 1:])
            if np.any(distances[:, :-1] > distances[:, 1:] + 1e-5 * row_scale + max(atol_sq, atol_l2)):
                return False

        # 3. Compute exact float64 squared distances for the candidate (query, index) pairs.
        cand_sq = np.empty((n_queries, k_eff), dtype=np.float64)
        batch_sz = max(1, min(n_queries, 256))
        for start in range(0, n_queries, batch_sz):
            end = min(n_queries, start + batch_sz)
            diff = points[indices[start:end]] - queries[start:end, np.newaxis, :]
            cand_sq[start:end] = np.sum(diff * diff, axis=-1)

        cand_l2 = np.sqrt(cand_sq)

        # 4. Reported distances must consistently match either squared L2 (faiss reference)
        #    or unsquared L2 (Euclidean norm per description), not mixed.
        rtol_dist = 1e-3
        match_sq = bool(np.allclose(distances, cand_sq, rtol=rtol_dist, atol=atol_sq))
        match_l2 = bool(np.allclose(distances, cand_l2, rtol=rtol_dist, atol=atol_l2))
        if not (match_sq or match_l2):
            return False

        # 5. Verify exact k-nearest neighbors in batches using exact float64 distances.
        for start in range(0, n_queries, batch_sz):
            end = min(n_queries, start + batch_sz)
            q_batch = queries[start:end]
            q_norm_sq = q_all_norm_sq[start:end, np.newaxis]
            # Squared distance matrix via BLAS gemm, clamped at 0.
            d_sq = q_norm_sq + pts_norm_sq[np.newaxis, :] - 2.0 * (q_batch @ points.T)
            np.maximum(d_sq, 0.0, out=d_sq)

            # Extract exact k_eff smallest squared distances per query.
            if k_eff < n_points:
                part_idx = np.argpartition(d_sq, k_eff - 1, axis=1)[:, :k_eff]
            else:
                part_idx = np.broadcast_to(np.arange(n_points)[np.newaxis, :], (end - start, n_points))

            # Recompute true float64 squared distances for the exact top-k candidates to avoid
            # any catastrophic cancellation in ||q||^2 + ||p||^2 - 2 q.p.
            true_diff = points[part_idx] - q_batch[:, np.newaxis, :]
            true_topk_sq = np.sort(np.sum(true_diff * true_diff, axis=-1), axis=1)

            c_sq = cand_sq[start:end]
            # Allow float32-level tolerance (faiss casts points/queries to float32).
            tol_knn = np.maximum(atol_sq, 1e-3 * true_topk_sq)
            if np.any(c_sq > true_topk_sq + tol_knn):
                return False
            # Also check cand_sq itself is non-decreasing within float32 tolerance.
            if k_eff > 1:
                c_tol = np.maximum(atol_sq, 1e-3 * np.maximum(c_sq[:, :-1], c_sq[:, 1:]))
                if np.any(c_sq[:, :-1] > c_sq[:, 1:] + c_tol):
                    return False

        return True
    except Exception:
        return False
