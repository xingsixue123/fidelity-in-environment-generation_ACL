import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        matrix = solution["distance_matrix"]
        n = graph.shape[0]
        if len(matrix) != n or any(len(row) != n for row in matrix):
            return False
        for i in range(n):
            for j in range(n):
                value = matrix[i][j]
                if value is None:
                    if not np.isinf(reference[i, j]):
                        return False
                else:
                    number = float(value)
                    if np.isinf(number):
                        if not np.isinf(reference[i, j]):
                            return False
                    elif abs(number - reference[i, j]) > 1e-6 * (1.0 + abs(reference[i, j])):
                        return False
        return True
    except Exception:
        return False
