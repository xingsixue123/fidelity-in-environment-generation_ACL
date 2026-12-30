import math
import numbers

import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=tuple(problem["shape"]),
        )
        candidate = solution["distance_matrix"]
    except Exception:
        return False

    try:
        n = graph.shape[0]
        if graph.shape[0] != graph.shape[1] or len(candidate) != n:
            return False
        distances = shortest_path(graph, method="D", directed=False)
        for i, row in enumerate(candidate):
            if len(row) != n:
                return False
            for j, value in enumerate(row):
                reference = distances[i, j]
                if np.isfinite(reference):
                    if not isinstance(value, numbers.Real) or not math.isfinite(value):
                        return False
                    if abs(float(value) - reference) > 1e-6 * (1.0 + abs(reference)):
                        return False
                else:
                    if value is not None:
                        if not isinstance(value, numbers.Real) or not math.isinf(value) or value < 0:
                            return False
        return True
    except Exception:
        return False
