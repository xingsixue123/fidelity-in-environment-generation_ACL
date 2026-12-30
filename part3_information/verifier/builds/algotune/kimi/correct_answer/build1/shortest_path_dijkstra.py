import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["shape"][0])
        raw = solution["distance_matrix"]
        if not isinstance(raw, (list, tuple, np.ndarray)) or len(raw) != n:
            return False
        actual = np.empty((n, n), dtype=float)
        for i in range(n):
            if len(raw[i]) != n:
                return False
            for j in range(n):
                value = raw[i][j]
                actual[i, j] = np.inf if value is None else float(value)
        if np.any(np.isnan(actual)):
            return False
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=tuple(problem["shape"]),
        )
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        for i in range(n):
            for j in range(n):
                if np.isinf(expected[i, j]):
                    if not np.isinf(actual[i, j]) or actual[i, j] < 0:
                        return False
                elif not np.isfinite(actual[i, j]) or not np.isclose(
                    actual[i, j], expected[i, j], rtol=2e-6, atol=2e-8
                ):
                    return False
        return True
    except Exception:
        return False
