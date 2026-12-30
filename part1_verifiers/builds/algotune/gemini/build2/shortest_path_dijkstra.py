import math
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _parse_distance_matrix(obj, n: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim == 1 and n == 0 and obj.size == 0:
            return np.empty((0, 0), dtype=np.float64)
        if obj.ndim != 2 or obj.shape != (n, n):
            return None
        if obj.dtype == np.bool_:
            return None
        if np.issubdtype(obj.dtype, np.number) and not np.issubdtype(obj.dtype, np.complexfloating):
            arr = obj.astype(np.float64)
            if np.any(np.isnan(arr)) or np.any(np.isneginf(arr)):
                return None
            return arr
        if obj.dtype == np.object_:
            rows_iter = obj.tolist()
        else:
            return None
    elif isinstance(obj, (list, tuple)):
        if len(obj) != n:
            return None
        if n == 0:
            return np.empty((0, 0), dtype=np.float64)
        # Fast C path when matrix contains only real numbers (no None entries)
        try:
            arr_raw = np.asarray(obj)
            if (
                arr_raw.ndim == 2
                and arr_raw.shape == (n, n)
                and arr_raw.dtype != np.bool_
                and np.issubdtype(arr_raw.dtype, np.number)
                and not np.issubdtype(arr_raw.dtype, np.complexfloating)
            ):
                arr = arr_raw.astype(np.float64, copy=False)
                if np.any(np.isnan(arr)) or np.any(np.isneginf(arr)):
                    return None
                return arr
        except ValueError:
            return None
        rows_iter = obj
    else:
        return None

    arr = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(rows_iter):
        if isinstance(row, (dict, str, bytes, set)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.shape[0] != n or row.dtype == np.bool_:
                return None
            row_items = row.tolist()
        elif isinstance(row, (list, tuple)):
            if len(row) != n:
                return None
            row_items = row
        else:
            return None
        for j, item in enumerate(row_items):
            if item is None:
                arr[i, j] = np.inf
            elif isinstance(item, (bool, np.bool_)):
                return None
            elif isinstance(item, (int, float, np.integer, np.floating)):
                v = float(item)
                if math.isnan(v) or (math.isinf(v) and v < 0):
                    return None
                arr[i, j] = v
            else:
                return None
    return arr


def is_solution(problem, solution) -> bool:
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

        sol_dist = _parse_distance_matrix(solution["distance_matrix"], n)
        if sol_dist is None:
            return False
        if n == 0:
            return True

        graph_csr = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=(n, n),
        )
        ref_dist = scipy.sparse.csgraph.shortest_path(
            csgraph=graph_csr, method="D", directed=False
        )

        ref_inf = np.isinf(ref_dist)
        sol_inf = np.isinf(sol_dist)
        if not np.array_equal(ref_inf, sol_inf):
            return False

        finite_mask = ~ref_inf
        if np.any(finite_mask):
            if not np.allclose(sol_dist[finite_mask], ref_dist[finite_mask], rtol=1e-5, atol=1e-6):
                return False

        return True
    except Exception:
        return False
