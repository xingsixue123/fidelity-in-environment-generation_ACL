"""Validator for the QR factorization task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        qr = solution["QR"]
        Q = np.asarray(qr["Q"], dtype=float)
        R = np.asarray(qr["R"], dtype=float)
        if Q.shape != (n, n) or R.shape != (n, m):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        scale = max(1.0, float(np.linalg.norm(A)))
        if np.linalg.norm(Q.T @ Q - np.eye(n)) > 1e-6 * max(1.0, n):
            return False
        if n > 1 and R.shape[0] > 1 and np.max(np.abs(np.tril(R, -1))) > 1e-6 * scale:
            return False
        if np.linalg.norm(Q @ R - A) > 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
