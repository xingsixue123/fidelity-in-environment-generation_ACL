import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["shape"][0])
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=(n, n))
        submitted = np.asarray(solution["distance_matrix"], dtype=object)
        if submitted.shape != (n, n):
            return False
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        for i in range(n):
            for j in range(n):
                value = submitted[i, j]
                if np.isinf(expected[i, j]):
                    if value is not None and not (isinstance(value, float) and np.isinf(value)):
                        return False
                elif value is None or not np.isfinite(float(value)) or abs(float(value) - expected[i, j]) > 1e-7 * max(1, abs(expected[i, j])):
                    return False
        return True
    except Exception:
        return False
