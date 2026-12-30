"""Validator for the KD-tree k-nearest-neighbour task."""
import numpy as np


def _as_index_array(values, q, k, n):
    arr = np.asarray(values)
    if arr.shape != (q, k):
        return None
    out = np.empty((q, k), dtype=np.int64)
    flat_in = arr.reshape(-1)
    flat_out = out.reshape(-1)
    for idx, v in enumerate(flat_in):
        if isinstance(v, (bool, np.bool_)):
            return None
        fv = float(v)
        if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
            return None
        iv = int(round(fv))
        if iv < 0 or iv >= n:
            return None
        flat_out[idx] = iv
    return out


def _check_block(points, queries, k, indices, distances):
    q = queries.shape[0]
    n = points.shape[0]
    idx = _as_index_array(indices, q, k, n)
    dist = np.asarray(distances, dtype=float)
    if idx is None or dist.shape != (q, k) or not np.all(np.isfinite(dist)):
        return False

    # Tight enough to catch wrong neighbours, loose enough for float32
    # distance computations: faiss (the reference) stores float32 vectors, and
    # the loss of precision is relatively large for very small distances.
    atol = 1e-5
    rtol = 1e-3
    all_squared = True
    all_euclid = True
    for i in range(q):
        if len(set(idx[i].tolist())) != k:
            return False
        if np.any(np.diff(dist[i]) < -1e-9):
            return False
        actual2 = np.sum((points - queries[i]) ** 2, axis=1)
        chosen2 = actual2[idx[i]]
        # Accept either squared L2 distances (what the reference faiss code
        # returns) or true Euclidean distances (what the prose describes).
        tol2 = atol + rtol * np.abs(chosen2)
        euclid = np.sqrt(np.maximum(chosen2, 0.0))
        tol1 = atol + rtol * np.abs(euclid)
        if not np.all(np.abs(dist[i] - chosen2) <= tol2):
            all_squared = False
        if not np.all(np.abs(dist[i] - euclid) <= tol1):
            all_euclid = False

        # Valid k nearest set: no point strictly closer than the kth distance
        # may be missing, and no returned point may be farther than the kth.
        kth = np.partition(actual2, k - 1)[k - 1]
        tie_tol = atol + rtol * max(1.0, abs(kth))
        if np.any(chosen2 > kth + tie_tol):
            return False
        strictly_closer = np.where(actual2 < kth - tie_tol)[0]
        if len(np.setdiff1d(strictly_closer, idx[i], assume_unique=False)) > 0:
            return False

    if not (all_squared or all_euclid):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2:
            return False
        if points.shape[1] != queries.shape[1]:
            return False
        n = points.shape[0]
        k = min(int(problem["k"]), n)
        if not _check_block(points, queries, k, solution["indices"], solution["distances"]):
            return False

        if problem.get("distribution") == "hypercube_shell":
            dim = points.shape[1]
            bqs = []
            for d in range(dim):
                q0 = np.zeros(dim)
                q0[d] = 0.0
                q1 = np.ones(dim)
                q1[d] = 1.0
                bqs.extend([q0, q1])
            bqs = np.asarray(bqs)
            if "boundary_indices" in solution and "boundary_distances" in solution:
                if not _check_block(points, bqs, k, solution["boundary_indices"], solution["boundary_distances"]):
                    return False
        return True
    except Exception:
        return False
