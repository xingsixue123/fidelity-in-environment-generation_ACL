"""Validator for the shortest_path_dijkstra task."""

from __future__ import annotations

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _parse_dist_scalar(val) -> float | None:
    """Parse distance entry: None or +inf -> +inf; finite real -> float; else None."""
    if val is None:
        return float("inf")
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, float, np.integer, np.floating)):
        fv = float(val)
        if np.isnan(fv) or np.isneginf(fv):
            return None
        return fv
    return None


def _parse_distance_matrix(obj, n: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if n == 0:
        if isinstance(obj, (list, tuple)) and len(obj) == 0:
            return np.empty((0, 0), dtype=np.float64)
        if isinstance(obj, np.ndarray) and obj.shape == (0, 0):
            return np.empty((0, 0), dtype=np.float64)
        return None

    if isinstance(obj, np.ndarray):
        if obj.shape != (n, n):
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or np.iscomplexobj(obj):
            return None
        if np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer):
            arr = obj.astype(np.float64, copy=False)
            if np.any(np.isnan(arr)) or np.any(np.isneginf(arr)):
                return None
            return arr
        if obj.dtype == object:
            out = np.empty((n, n), dtype=np.float64)
            for i in range(n):
                for j in range(n):
                    parsed = _parse_dist_scalar(obj[i, j])
                    if parsed is None:
                        return None
                    out[i, j] = parsed
            return out
        return None

    if len(obj) != n:
        return None
    out = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(obj):
        if not isinstance(row, (list, tuple, np.ndarray)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.shape[0] != n:
                return None
            if row.dtype == np.bool_ or np.issubdtype(row.dtype, np.bool_) or np.iscomplexobj(row):
                return None
            if np.issubdtype(row.dtype, np.floating) or np.issubdtype(row.dtype, np.integer):
                arr = row.astype(np.float64, copy=False)
                if np.any(np.isnan(arr)) or np.any(np.isneginf(arr)):
                    return None
                out[i] = arr
                continue
            vals = row.tolist()
        else:
            if len(row) != n:
                return None
            vals = row
        for j, v in enumerate(vals):
            parsed = _parse_dist_scalar(v)
            if parsed is None:
                return None
            out[i, j] = parsed
    return out


def is_solution(problem, solution) -> bool:
    """Validate all-pairs shortest path distance matrix for an undirected CSR graph."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("data", "indices", "indptr", "shape"):
            if key not in problem:
                return False

        shape = problem["shape"]
        if not isinstance(shape, (list, tuple)) or len(shape) != 2:
            return False
        n0, n1 = shape[0], shape[1]
        if (
            isinstance(n0, (bool, np.bool_))
            or isinstance(n1, (bool, np.bool_))
            or not isinstance(n0, (int, np.integer))
            or not isinstance(n1, (int, np.integer))
        ):
            return False
        n = int(n0)
        if n != int(n1) or n < 0:
            return False

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False

        cand = _parse_distance_matrix(solution["distance_matrix"], n)
        if cand is None:
            return False

        if n == 0:
            return True

        graph_csr = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=(n, n),
        )
        ref = scipy.sparse.csgraph.shortest_path(csgraph=graph_csr, method="D", directed=False)
        ref = np.asarray(ref, dtype=np.float64)
        if ref.shape != (n, n):
            return False

        # Exact match on unreachable (+inf / None) positions.
        ref_inf = np.isposinf(ref)
        cand_inf = np.isposinf(cand)
        if not np.array_equal(ref_inf, cand_inf):
            return False

        # Close match on all reachable finite distances.
        fin = ~ref_inf
        if np.any(fin):
            if np.any(cand[fin] < -1e-6):
                return False
            if not np.allclose(cand[fin], ref[fin], rtol=1e-5, atol=1e-6):
                return False

        return True
    except Exception:
        return False
