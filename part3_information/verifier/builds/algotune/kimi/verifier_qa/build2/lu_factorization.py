import numpy as np


def _matrix(value, shape):
    if not isinstance(value, (list, tuple)) and type(value) is not np.ndarray:
        return None
    array = np.asarray(value)
    if array.shape != shape or array.dtype.kind not in "biuf":
        return None
    array = np.asarray(array, dtype=float)
    return array if np.all(np.isfinite(array)) else None


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("LU")) is not dict:
            return False
        factors = solution["LU"]
        if not all(key in factors for key in ("P", "L", "U")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        P = _matrix(factors["P"], (n, n))
        L = _matrix(factors["L"], (n, n))
        U = _matrix(factors["U"], (n, n))
        if P is None or L is None or U is None:
            return False
        if np.any(np.abs(np.triu(L, 1)) > 1e-8) or np.any(np.abs(np.tril(U, -1)) > 1e-8):
            return False
        binary = (np.abs(P) <= 1e-8) | (np.abs(P - 1.0) <= 1e-8)
        if not np.all(binary):
            return False
        if not np.allclose(P.sum(axis=0), 1.0, rtol=0.0, atol=1e-8):
            return False
        if not np.allclose(P.sum(axis=1), 1.0, rtol=0.0, atol=1e-8):
            return False
        return bool(np.allclose(P @ L @ U, matrix, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
