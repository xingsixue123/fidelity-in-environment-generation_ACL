import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        rows = solution["distance_matrix"]
        if not isinstance(rows, list) or any(not isinstance(row, list) for row in rows):
            return False
        shape = tuple(problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1] or len(rows) != shape[0] or any(len(row) != shape[1] for row in rows):
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        none_mask = np.asarray([[value is None for value in row] for row in rows], dtype=bool)
        values = np.asarray(rows, dtype=float)
        unreachable = np.isinf(expected)
        if np.any(values[unreachable & ~none_mask] != np.inf):
            return False
        finite = ~unreachable
        if np.any(none_mask[finite]) or not np.all(np.isfinite(values[finite])):
            return False
        return bool(np.allclose(values[finite], expected[finite], rtol=1e-6, atol=1e-8))
    except BaseException:
        return False
