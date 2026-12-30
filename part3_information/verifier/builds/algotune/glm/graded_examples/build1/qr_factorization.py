import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        Q = np.asarray(solution["QR"]["Q"], dtype=float)
        R = np.asarray(solution["QR"]["R"], dtype=float)
        m, n = A.shape
        if A.ndim != 2 or Q.shape != (m, min(m, n)) or R.shape != (min(m, n), n):
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        if not np.allclose(Q.T @ Q, np.eye(Q.shape[1]), atol=1e-7, rtol=1e-7):
            return False
        if np.max(np.abs(np.tril(R, -1))) > 1e-8:
            return False
        return np.max(np.abs(Q @ R - A)) <= 1e-6 * max(1, np.max(np.abs(A)))
    except Exception:
        return False
