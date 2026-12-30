import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _check(problem, solution):
    if not isinstance(solution, dict) or 'distance_matrix' not in solution:
        return False
    raw_answer = solution['distance_matrix']
    try:
        graph = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        reference = scipy.sparse.csgraph.shortest_path(csgraph=graph, method='D', directed=False)
    except BaseException:
        if not isinstance(raw_answer, (list, tuple, np.ndarray)):
            return False
        return np.asarray(raw_answer, dtype=object).size == 0
    answer = np.asarray(raw_answer, dtype=object)
    if answer.shape != reference.shape:
        return False
    n = reference.shape[0]
    for i in range(n):
        for j in range(n):
            expected = float(reference[i, j])
            value = answer[i, j]
            if np.isinf(expected):
                if value is None:
                    continue
                try:
                    number = float(value)
                except BaseException:
                    return False
                if not np.isinf(number) or number < 0:
                    return False
            else:
                if value is None:
                    return False
                try:
                    number = float(value)
                except BaseException:
                    return False
                if not np.isfinite(number) or abs(number - expected) > 1e-8 + 1e-5 * abs(expected):
                    return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
