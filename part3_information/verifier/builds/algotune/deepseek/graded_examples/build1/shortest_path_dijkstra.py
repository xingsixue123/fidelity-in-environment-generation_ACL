"""Validator for the all-pairs shortest paths task."""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data"], dtype=float)
        indices = np.asarray(problem["indices"], dtype=np.int64)
        indptr = np.asarray(problem["indptr"], dtype=np.int64)
        shape = tuple(int(v) for v in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        n = shape[0]
        graph = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        rows = solution["distance_matrix"]
        if len(rows) != n:
            return False
        for i in range(n):
            row = rows[i]
            if len(row) != n:
                return False
            for j in range(n):
                value = row[j]
                r = float(ref[i, j])
                if np.isinf(r):
                    if value is not None:
                        try:
                            if not np.isinf(float(value)):
                                return False
                        except Exception:
                            return False
                else:
                    if value is None:
                        return False
                    try:
                        v = float(value)
                    except Exception:
                        return False
                    if not np.isfinite(v):
                        return False
                    if abs(v - r) > 1e-6 * max(1.0, abs(r)):
                        return False
        return True
    except Exception:
        return False
