"""Validator for shortest_path_dijkstra.

solution = {"distance_matrix": D} where D is a Python list (or tuple) of n rows, each row a Python
list (or tuple) of n entries; numpy arrays are rejected (the owner rejects them). Entries are finite
numbers for reachable pairs and None / +inf for unreachable pairs. Accept iff the unreachable pattern
equals that of the true all-pairs shortest-path matrix (scipy.sparse.csgraph.shortest_path,
undirected, Dijkstra) and every finite entry satisfies |d - ref| <= 1e-8 + 1e-5 * |ref|.
"""
import math
from numbers import Real

import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def is_solution(problem, solution) -> bool:
    try:
        import scipy.sparse
        import scipy.sparse.csgraph

        shape = tuple(int(v) for v in problem["shape"])
        n = shape[0]
        G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(csgraph=G, method="D", directed=False)

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        D = solution["distance_matrix"]
        if not isinstance(D, (list, tuple)) or len(D) != n:
            return False
        out = np.empty((n, n))
        for i, row in enumerate(D):
            if not isinstance(row, (list, tuple)) or len(row) != n:
                return False
            for j, v in enumerate(row):
                if v is None:
                    out[i, j] = np.inf
                elif isinstance(v, (bool, np.bool_)):
                    return False
                elif isinstance(v, (Real, np.integer, np.floating)):
                    fv = float(v)
                    if math.isnan(fv) or fv == -math.inf:
                        return False
                    out[i, j] = fv
                else:
                    return False
        ref_inf = np.isinf(ref)
        if np.any(np.isinf(out) != ref_inf):
            return False
        m = ~ref_inf
        return bool(np.all(np.abs(out[m] - ref[m]) <= _ATOL + _RTOL * np.abs(ref[m])))
    except Exception:
        return False
