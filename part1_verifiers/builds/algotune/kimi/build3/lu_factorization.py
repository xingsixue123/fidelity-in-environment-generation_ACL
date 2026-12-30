import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        factors = solution["LU"]
        permutation = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        if any(array.shape != (n, n) for array in (permutation, lower, upper)):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, permutation, lower, upper)):
            return False
        if not np.allclose(permutation, np.round(permutation), rtol=0.0, atol=1e-9):
            return False
        rounded = np.round(permutation)
        if np.any(rounded < 0) or np.any(rounded > 1):
            return False
        if not np.array_equal(rounded.sum(axis=0), np.ones(n)) or not np.array_equal(rounded.sum(axis=1), np.ones(n)):
            return False
        tolerance = 2e-7 * max(1.0, float(np.linalg.norm(matrix, ord=np.inf)))
        if not np.allclose(np.diag(lower), 1.0, rtol=1e-8, atol=1e-9):
            return False
        if np.max(np.abs(np.triu(lower, 1)), initial=0.0) > tolerance:
            return False
        if np.max(np.abs(np.tril(upper, -1)), initial=0.0) > tolerance:
            return False
        return bool(np.allclose(permutation @ lower @ upper, matrix, rtol=2e-7, atol=tolerance))
    except Exception:
        return False
