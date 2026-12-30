import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        factors = solution["LU"]
        permutation = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        size = matrix.shape[0]
        if permutation.shape != (size, size) or lower.shape != (size, size) or upper.shape != (size, size):
            return False
        if not all(np.all(np.isfinite(value)) for value in (matrix, permutation, lower, upper)):
            return False
        binary = (np.abs(permutation) < 1e-7) | (np.abs(permutation - 1.0) < 1e-7)
        if not np.all(binary) or not np.allclose(permutation.sum(axis=0), 1.0, atol=1e-7, rtol=0.0) or not np.allclose(permutation.sum(axis=1), 1.0, atol=1e-7, rtol=0.0):
            return False
        if not np.allclose(lower, np.tril(lower), rtol=0.0, atol=1e-8) or not np.allclose(np.diag(lower), 1.0, rtol=1e-7, atol=1e-8):
            return False
        if not np.allclose(upper, np.triu(upper), rtol=0.0, atol=1e-8):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        return bool(np.allclose(permutation @ lower @ upper, matrix, rtol=2e-7, atol=2e-7 * scale))
    except BaseException:
        return False
