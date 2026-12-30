import math

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        shape = tuple(int(v) for v in problem["shape"])
        if len(shape) != 2 or shape[0] != shape[1] or shape[0] < 0:
            return False
        graph = scipy.sparse.csr_matrix(
            (np.asarray(problem["data"], dtype=float),
             np.asarray(problem["indices"], dtype=np.int64),
             np.asarray(problem["indptr"], dtype=np.int64)),
            shape=shape,
        )
        expected = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        matrix = solution.get("distance_matrix")
        if not isinstance(matrix, (list, tuple, np.ndarray)):
            return False
        if len(matrix) != shape[0]:
            return False

        for i in range(shape[0]):
            row = matrix[i]
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != shape[1]:
                return False
            for j in range(shape[1]):
                want = float(expected[i, j])
                got = row[j]
                if math.isinf(want):
                    if got is None:
                        continue
                    try:
                        got_float = float(got)
                    except Exception:
                        return False
                    if not (math.isinf(got_float) and got_float > 0):
                        return False
                else:
                    if got is None:
                        return False
                    try:
                        got_float = float(got)
                    except Exception:
                        return False
                    if not math.isfinite(got_float):
                        return False
                    if abs(got_float - want) > 1e-6 * max(1.0, abs(want)) + 1e-8:
                        return False
        return True
    except Exception:
        return False
