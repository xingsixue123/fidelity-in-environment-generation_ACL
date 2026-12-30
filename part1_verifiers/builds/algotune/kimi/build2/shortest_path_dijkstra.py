import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        shape = tuple(problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]), shape=shape
        )
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        raw = solution["distance_matrix"]
        if not isinstance(raw, (list, tuple, np.ndarray)) or len(raw) != shape[0]:
            return False
        for i, row in enumerate(raw):
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != shape[0]:
                return False
            for j, value in enumerate(row):
                target = expected[i, j]
                if np.isinf(target):
                    if value is None:
                        continue
                    if isinstance(value, (bool, np.bool_)):
                        return False
                    if not np.isposinf(float(value)):
                        return False
                else:
                    if value is None or isinstance(value, (bool, np.bool_)):
                        return False
                    value = float(value)
                    if not np.isfinite(value) or not np.isclose(
                        value, target, rtol=1e-8, atol=1e-9
                    ):
                        return False
        return True
    except BaseException:
        return False
