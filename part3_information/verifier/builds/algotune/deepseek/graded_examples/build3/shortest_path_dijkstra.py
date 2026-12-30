import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data"], dtype=float).reshape(-1)
        indices = np.asarray(problem["indices"], dtype=np.int64).reshape(-1)
        indptr = np.asarray(problem["indptr"], dtype=np.int64).reshape(-1)
        shape = tuple(int(x) for x in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        n = shape[0]
        graph = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        ref = np.asarray(ref, dtype=float)
    except Exception:
        return False

    try:
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        M = solution["distance_matrix"]
        # Require the documented list-of-rows representation.
        if not isinstance(M, (list, tuple)) or len(M) != n:
            return False
        rtol = 1e-6
        atol = 1e-8
        for i in range(n):
            row = M[i]
            if not isinstance(row, (list, tuple)) or len(row) != n:
                return False
            for j in range(n):
                v = row[j]
                r = ref[i, j]
                if np.isinf(r):
                    if v is not None and not (isinstance(v, (int, float, np.number)) and np.isinf(v) and v > 0):
                        return False
                else:
                    if v is None or isinstance(v, bool):
                        return False
                    try:
                        fv = float(v)
                    except (TypeError, ValueError):
                        return False
                    if not np.isfinite(fv):
                        return False
                    if abs(fv - r) > atol + rtol * abs(r):
                        return False
        return True
    except Exception:
        return False
