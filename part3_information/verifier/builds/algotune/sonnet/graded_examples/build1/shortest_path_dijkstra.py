"""Validator for the shortest_path_dijkstra task.

solution = {"distance_matrix": n x n nested *lists* (rows are lists, as in the reference output; numpy arrays are
rejected, matching the owner's verdicts) of real numbers; None (or +inf) marks unreachable pairs}.
Every entry is compared with the all-pairs shortest-path matrix computed by scipy (undirected Dijkstra);
reachability pattern must match exactly, finite values must agree to rtol=1e-9 / atol=1e-9 (weights are integers, sums are exact).
"""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph

_ALLOWED = {float, int, type(None), np.float64, np.float32, np.float16,
            np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64}


def _reference(problem):
    g = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']),
                                shape=tuple(problem['shape']))
    return scipy.sparse.csgraph.shortest_path(csgraph=g, method='D', directed=False)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        D = solution['distance_matrix']
        n = int(problem['shape'][0])
        if int(problem['shape'][1]) != n:
            return False
        if not isinstance(D, list) or len(D) != n:
            return False
        rows = []
        for row in D:
            if not isinstance(row, list) or len(row) != n:
                return False
            if not set(map(type, row)) <= _ALLOWED:
                return False
            rows.append([np.inf if v is None else v for v in row])
        P = np.array(rows, dtype=np.float64)
        if P.shape != (n, n):
            return False
        if np.any(np.isnan(P)) or np.any(P == -np.inf):
            return False
        R = _reference(problem)
        if R.shape != P.shape:
            return False
        if not np.array_equal(np.isinf(R), np.isinf(P)):
            return False
        fin = np.isfinite(R)
        return bool(np.allclose(P[fin], R[fin], rtol=1e-9, atol=1e-9))
    except Exception:
        return False
