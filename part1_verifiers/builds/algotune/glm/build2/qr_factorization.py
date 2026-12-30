import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        Q = np.asarray(solution["QR"]["Q"], dtype=float)
        R = np.asarray(solution["QR"]["R"], dtype=float)
        if A.ndim != 2 or Q.ndim != 2 or R.ndim != 2 or Q.shape != (A.shape[0], A.shape[0]) or R.shape != A.shape:
            return False
        if not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        if not np.allclose(Q.T @ Q, np.eye(Q.shape[1]), atol=2e-5, rtol=1e-5):
            return False
        if not np.allclose(R, np.triu(R), atol=1e-7):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord=np.inf)))
        return bool(np.max(np.abs(Q @ R - A)) <= 1e-6 * scale)
    except Exception:
        return False
