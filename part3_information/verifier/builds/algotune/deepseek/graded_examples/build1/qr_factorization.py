"""Validator for the QR factorization task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        if m != n + 1:
            return False
        if not isinstance(solution, dict):
            return False
        qr = solution.get("QR")
        if not isinstance(qr, dict):
            return False
        Q = np.asarray(qr.get("Q"), dtype=float)
        R = np.asarray(qr.get("R"), dtype=float)
        if Q.shape != (n, n) or R.shape != (n, m):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        if np.max(np.abs(Q.T @ Q - np.eye(n))) > 1e-6:
            return False
        if n > 0 and np.max(np.abs(np.tril(R, -1))) > 1e-6 * max(1.0, float(np.max(np.abs(R)))):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))
        if float(np.linalg.norm(A - Q @ R)) > 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
