import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        submitted = solution["distance_matrix"]
        if not isinstance(submitted, list) or any(not isinstance(row, list) for row in submitted):
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        n = graph.shape[0]
        if len(submitted) != n or any(len(row) != n for row in submitted):
            return False
        expected = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        for i in range(n):
            for j in range(n):
                value = submitted[i][j]
                target = expected[i, j]
                if np.isinf(target):
                    if value is not None and not (isinstance(value, (int, float, np.number)) and np.isposinf(value)):
                        return False
                else:
                    if value is None or isinstance(value, (bool, np.bool_)):
                        return False
                    number = float(value)
                    if not np.isfinite(number) or not np.isclose(number, target, rtol=1e-6, atol=1e-8):
                        return False
        return True
    except Exception:
        return False
