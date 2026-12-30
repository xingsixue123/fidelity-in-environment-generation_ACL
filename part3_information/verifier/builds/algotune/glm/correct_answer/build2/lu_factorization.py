import numpy as np


def is_solution(problem, solution):
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        lu = solution["LU"]
        p = np.asarray(lu["P"], dtype=float)
        lower = np.asarray(lu["L"], dtype=float)
        upper = np.asarray(lu["U"], dtype=float)
        size = matrix.shape[0]
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or size == 0:
            return False
        if p.shape != (size, size) or lower.shape != (size, size) or upper.shape != (size, size):
            return False
        if not np.allclose(np.triu(lower, 1), 0, atol=1e-7):
            return False
        if not np.allclose(np.tril(upper, -1), 0, atol=1e-7):
            return False
        if not np.allclose(np.diag(lower), 1, atol=1e-7):
            return False
        if not np.allclose(p @ p.T, np.eye(size), atol=1e-7, rtol=1e-7):
            return False
        if not np.all((np.abs(p) < 1e-7) | (np.abs(p - 1) < 1e-7)):
            return False
        if not np.allclose(p @ lower @ upper, matrix, atol=1e-7, rtol=1e-7):
            return False
        return True
    except Exception:
        return False

