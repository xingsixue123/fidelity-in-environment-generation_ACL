import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        factors = solution["QR"]
        Q = np.asarray(factors["Q"], dtype=float)
        R = np.asarray(factors["R"], dtype=float)
        m, n = A.shape
        k = min(m, n)
        if Q.shape != (m, k) or R.shape != (k, n):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R)) and np.all(np.isfinite(A))):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))
        if not np.allclose(Q.T @ Q, np.eye(k), rtol=2e-6, atol=2e-7):
            return False
        if not np.allclose(R, np.triu(R), rtol=0.0, atol=2e-7 * scale):
            return False
        return bool(np.allclose(A, Q @ R, rtol=2e-6, atol=2e-7 * scale))
    except Exception:
        return False
