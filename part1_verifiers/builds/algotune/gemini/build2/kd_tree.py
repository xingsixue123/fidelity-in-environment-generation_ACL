import math
import numpy as np
from scipy.spatial.distance import cdist


def _parse_int_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape != (nrows, ncols):
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return obj.astype(np.int64)
    if isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        rows = []
        for row in obj:
            if isinstance(row, np.ndarray):
                if row.ndim != 1 or row.shape[0] != ncols:
                    return None
                if row.dtype == np.bool_ or not np.issubdtype(row.dtype, np.integer):
                    return None
                rows.append(row.astype(np.int64))
            elif isinstance(row, (list, tuple)):
                if len(row) != ncols:
                    return None
                rvals = []
                for item in row:
                    if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                        return None
                    rvals.append(int(item))
                rows.append(rvals)
            else:
                return None
        return np.array(rows, dtype=np.int64).reshape((nrows, ncols))
    return None


def _parse_float_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        arr_raw = obj
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
    else:
        return None
    if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
        return None
    if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
        return None
    arr = arr_raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _validate_knn_block(points: np.ndarray, queries: np.ndarray, k: int, idx_obj, dist_obj) -> bool:
    n_points = points.shape[0]
    n_queries = queries.shape[0]

    indices = _parse_int_2d(idx_obj, n_queries, k)
    distances = _parse_float_2d(dist_obj, n_queries, k)
    if indices is None or distances is None:
        return False

    if n_queries == 0 or k == 0:
        return True

    # Valid point indices in [0, n_points - 1]
    if int(np.min(indices)) < 0 or int(np.max(indices)) >= n_points:
        return False

    # All k neighbors for each query must be distinct
    if k > 1:
        sorted_idx = np.sort(indices, axis=1)
        if np.any(sorted_idx[:, 1:] == sorted_idx[:, :-1]):
            return False

    # Compute coordinate scale for float32 rounding tolerance (faiss uses float32)
    max_pt_sq = float(np.max(np.sum(points * points, axis=1))) if n_points > 0 else 1.0
    max_q_sq = float(np.max(np.sum(queries * queries, axis=1))) if n_queries > 0 else 1.0
    sq_scale = max(1.0, max_pt_sq, max_q_sq)
    l2_scale = math.sqrt(sq_scale)

    # Distances non-negative (allowing tiny -1e-5 from float32 ||p||^2 + ||q||^2 - 2 p.q cancellation)
    if float(np.min(distances)) < -1e-5 * sq_scale:
        return False

    # Reported distances sorted in ascending order per query
    if k > 1:
        if np.any(distances[:, :-1] > distances[:, 1:] + 1e-4 * np.maximum(1.0, np.abs(distances[:, 1:]))):
            return False

    # Exact float64 squared L2 distances for the returned indices
    chosen_pts = points[indices]  # (n_queries, k, dim)
    diff = chosen_pts - queries[:, None, :]
    d_sq_chosen = np.sum(diff * diff, axis=2)

    # True distances of returned neighbors must be sorted ascending (up to float32 tie tolerance)
    if k > 1:
        tie_tol = 1e-4 * np.maximum(d_sq_chosen[:, 1:], 0.0) + 1e-5 * sq_scale
        if np.any(d_sq_chosen[:, :-1] > d_sq_chosen[:, 1:] + tie_tol):
            return False

    # Compute exact k-smallest squared L2 distances per query in chunks to cap memory
    true_k_sq = np.empty((n_queries, k), dtype=np.float64)
    chunk_size = max(1, min(n_queries, 2_000_000 // max(1, n_points)))
    for start in range(0, n_queries, chunk_size):
        end = min(n_queries, start + chunk_size)
        d2 = cdist(queries[start:end], points, metric="sqeuclidean")
        if k < n_points:
            part = np.partition(d2, k - 1, axis=1)[:, :k]
            true_k_sq[start:end] = np.sort(part, axis=1)
        else:
            true_k_sq[start:end] = np.sort(d2, axis=1)

    # Check returned indices achieve the exact k-nearest distances (allowing float32 near-ties)
    if not np.allclose(d_sq_chosen, true_k_sq, rtol=1e-4, atol=1e-5 * sq_scale):
        return False

    # Check reported distances match consistently EITHER squared L2 (reference faiss.IndexFlatL2)
    # OR Euclidean L2 (description.txt), without mixing the two conventions.
    matches_sq = bool(np.allclose(distances, d_sq_chosen, rtol=1e-4, atol=1e-5 * sq_scale))
    if matches_sq:
        return True
    d_l2_chosen = np.sqrt(np.maximum(d_sq_chosen, 0.0))
    matches_l2 = bool(np.allclose(distances, d_l2_chosen, rtol=1e-4, atol=1e-5 * l2_scale))
    return matches_l2


def is_solution(problem, solution) -> bool:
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
        if points.ndim != 2 or queries.ndim != 2:
            return False
        if points.shape[1] != queries.shape[1]:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
            return False

        k_raw = problem["k"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = min(int(k_raw), points.shape[0])
        if k < 0:
            return False

        if not _validate_knn_block(points, queries, k, solution["indices"], solution["distances"]):
            return False

        # If hypercube_shell boundary queries are included in solution, validate them too
        if problem.get("distribution") == "hypercube_shell":
            has_bi = "boundary_indices" in solution
            has_bd = "boundary_distances" in solution
            if has_bi != has_bd:
                return False
            if has_bi and has_bd:
                dim = points.shape[1]
                bqs = []
                for d in range(dim):
                    q0 = np.zeros(dim, dtype=np.float64)
                    q1 = np.ones(dim, dtype=np.float64)
                    bqs.extend([q0, q1])
                bqs_arr = np.stack(bqs, axis=0)
                if not _validate_knn_block(
                    points, bqs_arr, k, solution["boundary_indices"], solution["boundary_distances"]
                ):
                    return False

        return True
    except Exception:
        return False
