import numbers
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        distances = solution["distance_matrix"]
        array = np.asarray(distances, dtype=object)
        if array.shape != expected.shape:
            return False
        for value, target in zip(array.flat, expected.flat):
            if np.isinf(target):
                if value is not None and not (isinstance(value, numbers.Real) and not isinstance(value, (bool, np.bool_)) and np.isposinf(value)):
                    return False
            else:
                if not isinstance(value, numbers.Real) or isinstance(value, (bool, np.bool_)):
                    return False
                numeric = float(value)
                if not np.isfinite(numeric) or not np.isclose(numeric, target, rtol=1e-8, atol=1e-8):
                    return False
        return True
    except Exception:
        return False
