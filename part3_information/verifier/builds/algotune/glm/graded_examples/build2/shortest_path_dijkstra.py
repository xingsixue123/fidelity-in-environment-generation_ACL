import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        answer = solution["distance_matrix"]
        if answer is None or len(answer) != reference.shape[0]:
            return False
        for row_index, row in enumerate(answer):
            if len(row) != reference.shape[1]:
                return False
            for column_index, value in enumerate(row):
                expected = reference[row_index, column_index]
                if np.isinf(expected):
                    if value is not None and np.isfinite(value):
                        return False
                elif value is None or not np.isfinite(value):
                    return False
                elif abs(float(value) - expected) > 1e-6 * max(1.0, abs(expected)):
                    return False
        return True
    except Exception:
        return False
