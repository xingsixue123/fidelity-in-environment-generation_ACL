import numpy as np
import scipy.sparse
import scipy.sparse.csgraph

from _validator_utils import numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("distance_matrix",)):
            return False
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        result = solution["distance_matrix"]
        if not isinstance(result, (list, tuple, np.ndarray)) or len(result) != expected.shape[0]:
            return False
        for row_index, row in enumerate(result):
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != expected.shape[1]:
                return False
            for column_index, value in enumerate(row):
                target = expected[row_index, column_index]
                if np.isinf(target):
                    if value is None:
                        continue
                    numeric_value = numeric_array(value)
                    if numeric_value is None or not np.isinf(numeric_value):
                        return False
                else:
                    numeric_value = numeric_array(value)
                    if numeric_value is None or not np.isfinite(numeric_value):
                        return False
                    if abs(float(numeric_value) - float(target)) > 1e-6 * max(1.0, abs(float(target))):
                        return False
        return True
    except Exception:
        return False

