import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, n = A.shape
        p = min(m, n)
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        Q = np.asarray(solution["QR"]["Q"], dtype=float)
        R = np.asarray(solution["QR"]["R"], dtype=float)
        if Q.shape != (m, p) or R.shape != (p, n):
            return False
        if not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")))
        tol = 1e-6 * scale
        if not np.allclose(Q.T @ Q, np.eye(p), rtol=0.0, atol=1e-6):
            return False
        for i in range(p):
            if np.any(np.abs(R[i + 1:, i]) > tol):
                return False
        return np.allclose(Q @ R, A, rtol=1e-6, atol=1e-6 * scale)
    except Exception:
        return False
