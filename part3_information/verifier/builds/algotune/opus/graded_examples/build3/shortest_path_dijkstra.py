"""Validator for shortest_path_dijkstra (all-pairs, undirected).

Accepted iff solution["distance_matrix"] is a Python list (or tuple) of n rows, each a list/tuple (not a numpy
array) of n entries, every entry being a real number equal to the true shortest-path distance
(|d - d*| <= 1e-6 * max(1, d*)) or, for unreachable pairs only, None / +inf.
"""
import math

import numpy as np

_TOL = 1e-6


def _check(problem, solution):
    import scipy.sparse
    import scipy.sparse.csgraph
    shape = tuple(int(x) for x in problem["shape"])
    n = shape[0]
    graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
    ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)

    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    dm = solution["distance_matrix"]
    if not isinstance(dm, (list, tuple)) or len(dm) != n:
        return False
    ok_types = {}
    for i, row in enumerate(dm):
        if not isinstance(row, (list, tuple)) or len(row) != n:
            return False
        for tp in set(map(type, row)):
            if tp not in ok_types:
                ok_types[tp] = tp is type(None) or (
                    issubclass(tp, (int, float, np.integer, np.floating)) and not issubclass(tp, (bool, np.bool_)))
            if not ok_types[tp]:
                return False
        arr = np.array([math.inf if x is None else x for x in row], dtype=np.float64)
        rref = ref[i]
        unreach = np.isinf(rref)
        if np.any(np.isnan(arr)):
            return False
        if not np.all(arr[unreach] == math.inf):
            return False
        fin = ~unreach
        if not np.all(np.abs(arr[fin] - rref[fin]) <= _TOL * np.maximum(1.0, np.abs(rref[fin]))):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
