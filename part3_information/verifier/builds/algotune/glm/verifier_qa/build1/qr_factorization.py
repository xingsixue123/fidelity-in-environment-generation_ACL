import numpy as np


def _array(value, dtype=float):
    array = np.asarray(value)
    return np.asarray(array, dtype=dtype)


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        A = _array(problem["matrix"])
        m, n = A.shape
        factors = solution["QR"]
        Q = _array(factors.get("Q"))
        R = _array(factors.get("R"))
        if Q.shape != (m, min(m, n)) or R.shape != (min(m, n), n):
            return False
        if not np.isfinite(A).all() or not np.isfinite(Q).all() or not np.isfinite(R).all():
            return False
        if not np.allclose(Q.T @ Q, np.eye(Q.shape[1]), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(Q @ R, A, rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(np.tril(R[:n, :n], -1), 0.0, rtol=0.0, atol=1e-6):
            return False
        return True
    except Exception:
        return False
