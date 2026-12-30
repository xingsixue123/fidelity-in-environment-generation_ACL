import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        shape = tuple(int(v) for v in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1] or shape[0] <= 0:
            return False
        data = np.asarray(problem["data"], dtype=float)
        indices = np.asarray(problem["indices"], dtype=int)
        indptr = np.asarray(problem["indptr"], dtype=int)
        if data.size != indices.size or indptr.size != shape[0] + 1:
            return False
        if not np.all(np.isfinite(data)):
            return False
        graph = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        matrix = np.asarray(solution["distance_matrix"], dtype=object)
        if matrix.shape != shape:
            return False
        for i in range(shape[0]):
            for j in range(shape[1]):
                expected = reference[i, j]
                value = matrix[i, j]
                if np.isinf(expected):
                    if value is None:
                        continue
                    try:
                        if np.isinf(float(value)):
                            continue
                    except Exception:
                        pass
                    return False
                try:
                    numeric = float(value)
                except Exception:
                    return False
                if not np.isfinite(numeric):
                    return False
                if abs(numeric - expected) > 1e-6 * max(1.0, abs(expected)) + 1e-9:
                    return False
        return True
    except Exception:
        return False
