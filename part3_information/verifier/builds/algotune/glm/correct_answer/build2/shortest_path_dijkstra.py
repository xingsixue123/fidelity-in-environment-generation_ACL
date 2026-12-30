import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution):
    try:
        shape = tuple(int(value) for value in problem["shape"])
        data = np.asarray(problem["data"], dtype=float)
        indices = np.asarray(problem["indices"], dtype=int)
        indptr = np.asarray(problem["indptr"], dtype=int)
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        graph = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        if np.any(data < 0) or np.any(indices < 0) or np.any(indices >= shape[0]):
            return False
        expected = shortest_path(graph, method="D", directed=True)
        result = np.asarray(solution["distance_matrix"], dtype=object)
        if result.shape != expected.shape:
            return False
        for row_expected, row_result in zip(expected, result):
            for value_expected, value_result in zip(row_expected, row_result):
                if np.isinf(value_expected):
                    if value_result is not None:
                        return False
                else:
                    try:
                        if value_result is None or not np.isfinite(float(value_result)):
                            return False
                        if not np.isclose(float(value_result), value_expected, atol=1e-8, rtol=1e-8):
                            return False
                    except (TypeError, ValueError):
                        return False
        return True
    except Exception:
        return False

