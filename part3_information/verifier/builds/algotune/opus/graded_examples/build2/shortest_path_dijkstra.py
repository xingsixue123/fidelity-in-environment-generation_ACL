"""Validator for shortest_path_dijkstra.

Solution {"distance_matrix": n x n} given as a Python list of lists (tuples also accepted) - numpy arrays are rejected,
as the owner's validator rejects the reference output converted to numpy arrays.  Entries are real numbers, with None
(or +inf) for unreachable pairs.  Compared with scipy.sparse.csgraph.shortest_path (Dijkstra, undirected): unreachable
pairs must be exactly the reference's unreachable pairs, and all finite distances must satisfy
numpy.isclose(d, ref, rtol=1e-5, atol=1e-8) (the generated weights are integers, so correct distances are exact).
"""
import math
import numbers

import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _reference(problem):
    import scipy.sparse
    import scipy.sparse.csgraph
    shape = tuple(int(x) for x in problem["shape"])
    g = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
    return scipy.sparse.csgraph.shortest_path(csgraph=g, method="D", directed=False)


def _check(problem, solution):
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = solution["distance_matrix"]
    if not isinstance(D, (list, tuple)):
        return False
    ref = _reference(problem)
    n = ref.shape[0]
    if len(D) != n:
        return False
    M = np.empty((n, n), dtype=float)
    for i, row in enumerate(D):
        if not isinstance(row, (list, tuple)) or len(row) != n:
            return False
        for j, x in enumerate(row):
            if x is None:
                M[i, j] = math.inf
            elif isinstance(x, (bool, np.bool_)) or not isinstance(x, numbers.Real):
                return False
            else:
                v = float(x)
                if math.isnan(v) or v == -math.inf:
                    return False
                M[i, j] = v
    ref_inf = np.isinf(ref)
    if not np.array_equal(np.isinf(M), ref_inf):
        return False
    fin = ~ref_inf
    return bool(np.all(np.isclose(M[fin], ref[fin], rtol=_RTOL, atol=_ATOL)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
