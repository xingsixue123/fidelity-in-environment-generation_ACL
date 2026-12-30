import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("LU")) is not dict:
            return False
        factors = solution["LU"]
        if not all(key in factors for key in ("P", "L", "U")):
            return False
        matrix = _array(problem["matrix"])
        permutation = _array(factors["P"])
        lower = _array(factors["L"])
        upper = _array(factors["U"])
        n = matrix.shape[0]
        if matrix.shape != (n, n) or any(a.shape != (n, n) for a in (permutation, lower, upper)):
            return False
        if not all(np.all(np.isfinite(a)) for a in (permutation, lower, upper)):
            return False
        near_zero = np.abs(permutation) <= 1e-8
        near_one = np.abs(permutation - 1.0) <= 1e-8
        if not np.all(near_zero | near_one):
            return False
        if not np.allclose(permutation.sum(axis=0), 1.0, rtol=0.0, atol=1e-8):
            return False
        if not np.allclose(permutation.sum(axis=1), 1.0, rtol=0.0, atol=1e-8):
            return False
        if not np.all(near_one.sum(axis=0) == 1) or not np.all(near_one.sum(axis=1) == 1):
            return False
        if np.any(np.abs(np.triu(lower, 1)) > 1e-8):
            return False
        if np.any(np.abs(np.tril(upper, -1)) > 1e-8):
            return False
        reconstructed = permutation @ lower @ upper
        return bool(np.allclose(reconstructed, matrix, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
