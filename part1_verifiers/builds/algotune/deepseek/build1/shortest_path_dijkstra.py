import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        shape = tuple(int(x) for x in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        n = shape[0]
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]), shape=shape
        )
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        if not isinstance(solution, dict):
            return False
        got = solution["distance_matrix"]
        if len(got) != n:
            return False
        for i in range(n):
            if len(got[i]) != n:
                return False
            for j in range(n):
                value = got[i][j]
                if np.isinf(expected[i, j]):
                    if value is not None and not (isinstance(value, (int, float, np.number)) and np.isposinf(value)):
                        return False
                else:
                    if value is None:
                        return False
                    value = float(value)
                    if not np.isfinite(value):
                        return False
                    if abs(value - float(expected[i, j])) > 1e-7 * max(1.0, abs(float(expected[i, j]))):
                        return False
        return True
    except Exception:
        return False
