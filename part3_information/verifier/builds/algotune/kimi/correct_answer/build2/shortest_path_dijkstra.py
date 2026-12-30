import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=tuple(problem["shape"]),
        )
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        raw = solution["distance_matrix"]
        if not isinstance(raw, (list, tuple, np.ndarray)) or len(raw) != graph.shape[0]:
            return False
        result = np.empty(expected.shape, dtype=float)
        for i, row in enumerate(raw):
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != graph.shape[1]:
                return False
            for j, value in enumerate(row):
                if value is None:
                    result[i, j] = np.inf
                elif isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
                    return False
                else:
                    result[i, j] = float(value)
        unreachable = np.isinf(expected)
        if np.any(~np.isinf(result[unreachable]) | (result[unreachable] < 0)):
            return False
        reachable = ~unreachable
        if not np.all(np.isfinite(result[reachable])):
            return False
        return bool(np.allclose(result[reachable], expected[reachable], rtol=1e-8, atol=1e-8))
    except Exception:
        return False
