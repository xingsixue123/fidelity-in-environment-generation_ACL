import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        n = matrix.shape[0]
        nested = solution.get("LU")
        if not isinstance(nested, dict):
            return False
        permutation = np.asarray(nested["P"], dtype=float)
        lower = np.asarray(nested["L"], dtype=float)
        upper = np.asarray(nested["U"], dtype=float)
        if permutation.shape != (n, n) or lower.shape != (n, n) or upper.shape != (n, n):
            return False
        if not (np.all(np.isfinite(permutation)) and np.all(np.isfinite(lower)) and np.all(np.isfinite(upper))):
            return False
        if not np.array_equal(permutation, permutation.astype(int)):
            return False
        if not np.array_equal(permutation.sum(axis=0), np.ones(n)) or not np.array_equal(permutation.sum(axis=1), np.ones(n)):
            return False
        if not np.all((permutation == 0) | (permutation == 1)):
            return False
        if not np.allclose(lower, np.tril(lower), atol=1e-8) or not np.allclose(np.diag(lower), 1.0, atol=1e-8):
            return False
        if not np.allclose(upper, np.triu(upper), atol=1e-8):
            return False
        reconstruction = permutation @ lower @ upper
        tolerance = 1e-6 * max(1.0, float(np.linalg.norm(matrix)))
        return float(np.linalg.norm(reconstruction - matrix)) <= tolerance
    except Exception:
        return False
