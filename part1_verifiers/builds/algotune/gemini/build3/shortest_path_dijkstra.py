"""Validator for shortest_path_dijkstra."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _parse_distance_matrix(obj: Any, n: int) -> np.ndarray | None:
    """Parse (n, n) distance matrix where None or +inf denotes unreachable (+inf)."""
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None

    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape != (n, n):
            return None
        if n == 0:
            return np.empty((0, 0), dtype=np.float64)
        if np.issubdtype(obj.dtype, np.integer) or np.issubdtype(obj.dtype, np.floating):
            out = obj.astype(np.float64, copy=False)
            if np.any(np.isnan(out)) or np.any(np.isneginf(out)):
                return None
            return out
        if obj.dtype == np.bool_:
            return None
        if obj.dtype != object:
            return None
        # Object ndarray (may contain None + floats)
        out = np.empty((n, n), dtype=np.float64)
        for i in range(n):
            for j in range(n):
                val = obj[i, j]
                if val is None:
                    out[i, j] = np.inf
                elif isinstance(val, (bool, np.bool_)):
                    return None
                elif isinstance(val, (int, float, np.integer, np.floating)):
                    fval = float(val)
                    if math.isnan(fval) or (math.isinf(fval) and fval < 0):
                        return None
                    out[i, j] = fval
                else:
                    return None
        return out

    # Python list/tuple
    if len(obj) != n:
        return None
    if n == 0:
        return np.empty((0, 0), dtype=np.float64)

    out = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(obj):
        if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != n:
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1:
                return None
            if np.issubdtype(row.dtype, np.integer) or np.issubdtype(row.dtype, np.floating):
                r = row.astype(np.float64, copy=False)
                if np.any(np.isnan(r)) or np.any(np.isneginf(r)):
                    return None
                out[i] = r
                continue
        for j, val in enumerate(row):
            if val is None:
                out[i, j] = np.inf
            elif isinstance(val, (bool, np.bool_)):
                return None
            elif isinstance(val, (int, float, np.integer, np.floating)):
                fval = float(val)
                if math.isnan(fval) or (math.isinf(fval) and fval < 0):
                    return None
                out[i, j] = fval
            else:
                return None
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("data", "indices", "indptr", "shape"):
            if key not in problem:
                return False
        if "distance_matrix" not in solution:
            return False

        shape = tuple(problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1] or shape[0] < 0:
            return False
        n = int(shape[0])

        sol = _parse_distance_matrix(solution["distance_matrix"], n)
        if sol is None:
            return False
        if n == 0:
            return True

        graph_csr = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=(n, n),
        )
        ref = scipy.sparse.csgraph.shortest_path(
            csgraph=graph_csr,
            method="D",
            directed=False,
        )

        ref_inf = np.isinf(ref)
        sol_inf = np.isinf(sol)
        if not np.array_equal(ref_inf, sol_inf):
            return False

        finite_mask = ~ref_inf
        if np.any(finite_mask):
            r_fin = ref[finite_mask]
            s_fin = sol[finite_mask]
            tol = 1e-5 * np.abs(r_fin) + 1e-8
            if np.any(np.abs(s_fin - r_fin) > tol):
                return False

        return True
    except Exception:
        return False
