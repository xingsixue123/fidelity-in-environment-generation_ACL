import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("QR")) is not dict:
            return False
        factors = solution["QR"]
        if "Q" not in factors or "R" not in factors:
            return False
        matrix = _array(problem["matrix"])
        q = _array(factors["Q"])
        r = _array(factors["R"])
        if matrix.ndim != 2:
            return False
        n, width = matrix.shape
        if q.shape != (n, n) or r.shape != (n, width):
            return False
        if not np.all(np.isfinite(q)) or not np.all(np.isfinite(r)):
            return False
        if not np.allclose(q.T @ q, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        if not np.allclose(q @ r, matrix, rtol=0.0, atol=1e-6):
            return False
        return bool(not np.any(np.abs(np.tril(r[:, :n], -1)) > 1e-6))
    except Exception:
        return False
