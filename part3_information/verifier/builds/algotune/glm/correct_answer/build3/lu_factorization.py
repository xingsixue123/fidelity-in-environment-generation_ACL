import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        decomposition = solution["LU"]
        permutation = np.asarray(decomposition["P"], dtype=float)
        lower = np.asarray(decomposition["L"], dtype=float)
        upper = np.asarray(decomposition["U"], dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        if not np.isfinite(matrix).all():
            return False
        if permutation.shape != (n, n) or lower.shape != (n, n) or upper.shape != (n, n):
            return False
        if not (np.isfinite(permutation).all() and np.isfinite(lower).all() and np.isfinite(upper).all()):
            return False
        if np.max(np.abs(permutation.sum(axis=0) - 1)) > 1e-7 or np.max(np.abs(permutation.sum(axis=1) - 1)) > 1e-7:
            return False
        if np.any((permutation != 0) & (permutation != 1)):
            return False
        if np.any(np.abs(np.diag(lower) - 1.0) > 1e-7):
            return False
        row, col = np.triu_indices(n, 1)
        if np.any(np.abs(lower[row, col]) > 1e-7):
            return False
        row, col = np.tril_indices(n, -1)
        if np.any(np.abs(upper[row, col]) > 1e-7):
            return False
        product = permutation @ lower @ upper
        return np.allclose(product, matrix, rtol=1e-6, atol=1e-7 * (1.0 + np.linalg.norm(matrix)))
    except Exception:
        return False
