import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        answer = solution.get("distance_matrix")
        if not isinstance(answer, list):
            return False
        if reference.shape[0] == 0:
            return answer == []
        if len(answer) != reference.shape[0]:
            return False
        for i, row in enumerate(answer):
            if not isinstance(row, list) or len(row) != reference.shape[1]:
                return False
            for j, value in enumerate(row):
                if np.isinf(reference[i, j]):
                    if value is not None:
                        return False
                else:
                    if not isinstance(value, (int, float, np.integer, np.floating)) or not np.isfinite(value):
                        return False
                    if abs(float(value) - reference[i, j]) > 1e-8 + 1e-5 * abs(reference[i, j]):
                        return False
        return True
    except Exception:
        return False
