import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        try:
            reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
            reference_ok = True
        except Exception:
            reference = None
            reference_ok = False
        answer = solution["distance_matrix"]
        if not reference_ok:
            return len(answer) == 0
        n = reference.shape[0]
        if len(answer) != n:
            return False
        for i, row in enumerate(answer):
            if len(row) != n:
                return False
            for j, value in enumerate(row):
                if value is None or value == np.inf:
                    if np.isfinite(reference[i, j]):
                        return False
                    continue
                value = float(value)
                if not np.isfinite(value) or abs(value - reference[i, j]) > 1e-8 + 1e-5 * abs(reference[i, j]):
                    return False
        return True
    except Exception:
        return False
