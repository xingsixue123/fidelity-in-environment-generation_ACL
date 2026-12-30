import math
import numpy as np

_RTOL = 1e-6
_ATOL = 1e-9


def _is_num(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def is_solution(problem, solution) -> bool:
    try:
        import scipy.sparse
        import scipy.sparse.csgraph
        shape = tuple(int(v) for v in problem["shape"])
        n = shape[0]
        if len(shape) != 2 or shape[0] != shape[1] or n < 0:
            return False

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        rows = solution["distance_matrix"]
        # the answer is a list of n lists (None marks "no path"); numpy containers are not accepted
        if not isinstance(rows, (list, tuple)) or len(rows) != n:
            return False
        got = np.empty((n, n), dtype=np.float64)
        for i, row in enumerate(rows):
            if not isinstance(row, (list, tuple)) or len(row) != n:
                return False
            for j, x in enumerate(row):
                if x is None:
                    got[i, j] = np.inf
                elif _is_num(x):
                    v = float(x)
                    if math.isnan(v) or v == -math.inf:
                        return False
                    got[i, j] = v
                else:
                    return False

        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        ref = np.asarray(ref, dtype=np.float64)

        # unreachable pairs must coincide exactly, finite distances must agree
        if not np.array_equal(np.isinf(got), np.isinf(ref)):
            return False
        fin = np.isfinite(ref)
        if not np.all(np.abs(got[fin] - ref[fin]) <= _ATOL + _RTOL * np.abs(ref[fin])):
            return False
        return True
    except Exception:
        return False
