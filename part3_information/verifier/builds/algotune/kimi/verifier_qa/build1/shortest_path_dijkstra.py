import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "distance_matrix" not in solution:
            return False
        try:
            graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
            reference = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        except Exception:
            raw_empty = solution["distance_matrix"]
            return bool((type(raw_empty) is list and len(raw_empty) == 0) or (type(raw_empty) is np.ndarray and raw_empty.size == 0))
        raw = solution["distance_matrix"]
        if type(raw) is not np.ndarray and not isinstance(raw, (list, tuple)):
            return False
        if len(raw) != reference.shape[0]:
            return False
        finite_answer = np.empty(reference.shape, dtype=bool)
        answer = np.empty(reference.shape, dtype=float)
        for i in range(reference.shape[0]):
            if len(raw[i]) != reference.shape[1]:
                return False
            for j, value in enumerate(raw[i]):
                if value is None:
                    finite_answer[i, j] = False
                    answer[i, j] = np.inf
                    continue
                if isinstance(value, (str, bytes, bool, np.bool_)):
                    return False
                answer[i, j] = float(value)
                if np.isnan(answer[i, j]):
                    return False
                finite_answer[i, j] = bool(np.isfinite(answer[i, j]))
        finite_reference = np.isfinite(reference)
        if not np.array_equal(finite_answer, finite_reference):
            return False
        return bool(np.allclose(answer[finite_reference], reference[finite_reference], rtol=1e-5, atol=1e-8))
    except Exception:
        return False
