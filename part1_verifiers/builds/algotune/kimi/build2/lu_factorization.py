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
        n = matrix.shape[0]
        if any(factor.shape != (n, n) for factor in (permutation, lower, upper)):
            return False
        if not all(np.all(np.isfinite(factor)) for factor in (permutation, lower, upper)):
            return False
        tolerance = 1e-8
        if not np.allclose(permutation, np.round(permutation), rtol=0, atol=tolerance):
            return False
        rounded = np.round(permutation)
        if not np.all((rounded == 0) | (rounded == 1)):
            return False
        if not np.array_equal(rounded.sum(axis=0), np.ones(n)) or not np.array_equal(
            rounded.sum(axis=1), np.ones(n)
        ):
            return False
        if not np.allclose(np.diag(lower), np.ones(n), rtol=0, atol=1e-8):
            return False
        if not np.allclose(np.triu(lower, 1), 0, rtol=0, atol=1e-9):
            return False
        if not np.allclose(np.tril(upper, -1), 0, rtol=0, atol=1e-9):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix)))
        return bool(np.allclose(permutation @ lower @ upper, matrix, rtol=1e-7, atol=1e-8 * scale))
    except BaseException:
        return False
