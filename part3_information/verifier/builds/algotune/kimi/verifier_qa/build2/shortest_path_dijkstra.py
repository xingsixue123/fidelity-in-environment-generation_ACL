import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "distance_matrix" not in solution:
            return False
        raw = solution["distance_matrix"]
        try:
            graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
            graph.check_format(full_check=True)
            reference = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        except Exception:
            return (isinstance(raw, (list, tuple)) and len(raw) == 0) or (type(raw) is np.ndarray and raw.size == 0)
        if not isinstance(raw, (list, tuple)) and type(raw) is not np.ndarray:
            return False
        array = np.asarray(raw, dtype=object)
        if array.shape != reference.shape:
            return False
        candidate = np.empty(reference.shape, dtype=float)
        none_mask = np.zeros(reference.shape, dtype=bool)
        for index in np.ndindex(reference.shape):
            value = array[index]
            if value is None:
                none_mask[index] = True
                candidate[index] = np.inf
            elif isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            else:
                candidate[index] = float(value)
        unreachable = np.isinf(reference)
        if np.any(none_mask & ~unreachable) or np.any(np.isposinf(candidate) & ~unreachable):
            return False
        if not np.array_equal(unreachable, none_mask | np.isposinf(candidate)):
            return False
        finite = ~unreachable
        if np.any(~np.isfinite(candidate[finite])):
            return False
        return bool(np.all(np.abs(candidate[finite] - reference[finite]) <= 1e-8 + 1e-5 * np.abs(reference[finite])))
    except Exception:
        return False
