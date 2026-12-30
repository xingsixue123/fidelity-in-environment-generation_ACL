import numpy as np

from _validator_utils import finite_array, matrix_pair_close, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("QR",)):
            return False
        if not valid_mapping_keys(solution["QR"], ("Q", "R")):
            return False
        matrix = finite_array(problem["matrix"])
        Q = finite_array(solution["QR"]["Q"])
        R = finite_array(solution["QR"]["R"])
        if matrix is None or Q is None or R is None or matrix.ndim != 2:
            return False
        n_rows, n_columns = matrix.shape
        inner_dimension = min(n_rows, n_columns)
        if Q.shape != (n_rows, inner_dimension) or R.shape != (inner_dimension, n_columns):
            return False
        if not np.allclose(Q.T @ Q, np.eye(inner_dimension), atol=1e-5, rtol=1e-5):
            return False
        if not np.allclose(R, np.triu(R), atol=1e-6 * max(1.0, np.max(np.abs(matrix))), rtol=0):
            return False
        return matrix_pair_close(Q @ R, matrix, atol=1e-6, rtol=1e-6)
    except Exception:
        return False

