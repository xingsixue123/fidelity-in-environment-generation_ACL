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
        if type(solution) is not dict or type(solution.get("QR")) is not dict:
            return False
        factors = solution["QR"]
        if "Q" not in factors or "R" not in factors:
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        n, m = matrix.shape
        width = min(n, m)
        Q = _matrix(factors["Q"], (n, width))
        R = _matrix(factors["R"], (width, m))
        if Q is None or R is None:
            return False
        if np.any(np.abs(np.tril(R[:, :min(n, m)], -1)) > 1e-6):
            return False
        if not np.allclose(Q.T @ Q, np.eye(width), rtol=0.0, atol=1e-6):
            return False
        return bool(np.allclose(Q @ R, matrix, rtol=0.0, atol=1e-6))
    except Exception:
        return False
