import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        qr = solution.get("QR")
        if not isinstance(qr, dict):
            return False
        Q = np.asarray(qr.get("Q"), dtype=float)
        R = np.asarray(qr.get("R"), dtype=float)
        if Q.ndim != 2 or R.ndim != 2 or not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        m, columns = A.shape
        if Q.shape[0] != m or Q.shape[1] == 0 or Q.shape[1] > m or R.shape != (Q.shape[1], columns):
            return False
        k = Q.shape[1]
        if not np.allclose(Q.T @ Q, np.eye(k), rtol=1e-6, atol=1e-6):
            return False
        scale = max(1.0, float(np.max(np.abs(A))) if A.size else 1.0,
                    float(np.max(np.abs(R))) if R.size else 1.0)
        tol = 1e-7 * scale
        if k > 1 and np.any(np.abs(np.tril(R, k=-1)) > tol):
            return False
        return bool(np.allclose(Q @ R, A, rtol=1e-6, atol=tol))
    except Exception:
        return False
