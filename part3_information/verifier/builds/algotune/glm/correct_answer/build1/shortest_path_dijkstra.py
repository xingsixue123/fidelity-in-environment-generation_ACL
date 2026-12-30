import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        shape = tuple(int(value) for value in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1]:
            return False
        n = shape[0]
        data = np.asarray(problem["data"], dtype=float)
        indices = np.asarray(problem["indices"], dtype=int)
        indptr = np.asarray(problem["indptr"], dtype=int)
        if data.ndim != 1 or indices.shape != data.shape or indptr.shape != (n + 1,):
            return False
        if np.any(data < 0) or not np.all(np.isfinite(data)) or np.any(indices < 0) or np.any(indices >= n):
            return False
        if indptr[0] != 0 or np.any(np.diff(indptr) < 0) or indptr[-1] != len(data):
            return False
        graph = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        expected = shortest_path(graph, method="D", directed=False)
        rows = solution.get("distance_matrix")
        if not isinstance(rows, (list, tuple, np.ndarray)) or len(rows) != n:
            return False
        actual = np.empty((n, n), dtype=float)
        for i, row in enumerate(rows):
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != n:
                return False
            for j, value in enumerate(row):
                if value is None:
                    actual[i, j] = np.inf
                else:
                    actual[i, j] = float(value)
        if np.any(actual < -1e-8) or np.any(np.diag(actual) > 1e-8):
            return False
        finite = np.isfinite(expected) & np.isfinite(actual)
        if not np.array_equal(np.isfinite(expected), np.isfinite(actual)):
            return False
        scale = max(1.0, float(np.max(expected[finite], initial=0.0)))
        return bool(np.allclose(actual[finite], expected[finite], rtol=1e-7, atol=1e-7 * scale))
    except Exception:
        return False
