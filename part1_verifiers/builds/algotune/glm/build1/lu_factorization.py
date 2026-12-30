import numpy as np

from _validator_utils import finite_array, matrix_pair_close, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("LU",)):
            return False
        matrix = finite_array(problem["matrix"])
        if matrix is None or matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if not valid_mapping_keys(solution["LU"], ("P", "L", "U")):
            return False
        P = finite_array(solution["LU"]["P"])
        L = finite_array(solution["LU"]["L"])
        U = finite_array(solution["LU"]["U"])
        if P is None or L is None or U is None:
            return False
        size = matrix.shape[0]
        if P.shape != (size, size) or L.shape != (size, size) or U.shape != (size, size):
            return False
        tolerance = 1e-7 * max(1.0, np.max(np.abs(matrix)))
        if not np.allclose(P, np.rint(P), atol=tolerance, rtol=0):
            return False
        P = np.rint(P).astype(np.int64)
        if not np.all(np.isin(P, (0, 1))):
            return False
        if not np.all(P.sum(axis=0) == 1) or not np.all(P.sum(axis=1) == 1):
            return False
        if not np.allclose(L, np.tril(L), atol=tolerance, rtol=0):
            return False
        if not np.allclose(np.diag(L), 1.0, atol=tolerance, rtol=tolerance):
            return False
        if not np.allclose(U, np.triu(U), atol=tolerance, rtol=0):
            return False
        return matrix_pair_close(P @ L @ U, matrix, atol=1e-6, rtol=1e-6)
    except Exception:
        return False

