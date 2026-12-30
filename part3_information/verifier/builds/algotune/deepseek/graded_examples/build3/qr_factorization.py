import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2:
            return False
        m, ncol = A.shape
        if not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict):
            return False
        Q = np.asarray(qr["Q"], dtype=float)
        R = np.asarray(qr["R"], dtype=float)
        # Reduced QR of an m x ncol matrix: Q is m x m and R is m x ncol.
        if Q.shape != (m, m) or R.shape != (m, ncol):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        scale = max(1.0, float(np.linalg.norm(A, "fro")))
        if np.max(np.abs(Q.T @ Q - np.eye(m))) > 1e-6:
            return False
        # R must be upper triangular (entry (i,j) with i>j is zero).
        if m > 0 and np.max(np.abs(np.tril(R, -1))) > 1e-8 * scale:
            return False
        err = np.linalg.norm(A - Q @ R, "fro")
        return bool(err <= 1e-6 * scale)
    except Exception:
        return False
