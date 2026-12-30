import math
import numbers

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        answer_values = solution["distance_matrix"]
        if isinstance(answer_values, np.ndarray):
            answer_values = answer_values.tolist()
        if not isinstance(answer_values, list) or len(answer_values) != graph.shape[0]:
            return False
        try:
            reference = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        except Exception:
            return not answer_values
        for i, row_values in enumerate(answer_values):
            if isinstance(row_values, np.ndarray):
                row_values = row_values.tolist()
            if not isinstance(row_values, list) or len(row_values) != graph.shape[1]:
                return False
            for j, value in enumerate(row_values):
                reference_value = reference[i, j]
                if np.isinf(reference_value):
                    if value is not None:
                        return False
                elif not isinstance(value, numbers.Real) or not math.isfinite(float(value)):
                    return False
                elif abs(float(value) - float(reference_value)) > 1e-8 + 1e-5 * abs(float(reference_value)):
                    return False
        return True
    except Exception:
        return False
