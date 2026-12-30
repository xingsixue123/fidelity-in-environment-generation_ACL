import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        n = matrix.shape[0]
        factors = solution["LU"]
        permutation = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        if matrix.shape != (n, n) or any(a.shape != (n, n) for a in (permutation, lower, upper)):
            return False
        if not all(np.all(np.isfinite(a)) for a in (permutation, lower, upper)):
            return False
        binary = np.isclose(permutation, 0.0, rtol=0.0, atol=1e-8) | np.isclose(permutation, 1.0, rtol=0.0, atol=1e-8)
        if not np.all(binary) or not np.allclose(permutation.sum(axis=0), 1.0, rtol=0.0, atol=1e-8) or not np.allclose(permutation.sum(axis=1), 1.0, rtol=0.0, atol=1e-8):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix), initial=0.0)))
        if np.max(np.abs(np.diag(lower) - 1.0), initial=0.0) > 1e-8:
            return False
        if np.max(np.abs(np.triu(lower, 1)), initial=0.0) > 1e-8 * scale:
            return False
        if np.max(np.abs(np.tril(upper, -1)), initial=0.0) > 1e-8 * scale:
            return False
        return bool(np.allclose(permutation @ lower @ upper, matrix, rtol=1e-6, atol=1e-8 * scale))
    except Exception:
        return False
