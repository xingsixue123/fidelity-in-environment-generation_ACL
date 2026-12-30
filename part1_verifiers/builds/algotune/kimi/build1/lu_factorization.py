import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        factors = solution["LU"]
        permutation = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        size = matrix.shape[0]
        shape = (size, size)
        if permutation.shape != shape or lower.shape != shape or upper.shape != shape:
            return False
        arrays = (matrix, permutation, lower, upper)
        if not all(np.all(np.isfinite(array)) for array in arrays):
            return False
        if not np.allclose(permutation, np.clip(np.rint(permutation), 0, 1), rtol=0, atol=1e-9):
            return False
        if not np.allclose(permutation.sum(axis=0), 1, rtol=0, atol=1e-8) or not np.allclose(permutation.sum(axis=1), 1, rtol=0, atol=1e-8):
            return False
        if not np.allclose(np.diag(lower), 1, rtol=0, atol=1e-9):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix))) if size else 1.0)
        if not np.allclose(lower, np.tril(lower), rtol=0, atol=1e-9 * scale):
            return False
        if not np.allclose(upper, np.triu(upper), rtol=0, atol=1e-9 * scale):
            return False
        return bool(np.allclose(matrix, permutation @ lower @ upper, rtol=1e-8, atol=1e-9 * scale))
    except Exception:
        return False
