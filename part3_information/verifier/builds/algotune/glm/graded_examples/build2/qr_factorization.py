import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        factors = solution["QR"]
        if not {"Q", "R"}.issubset(factors):
            return False
        Q = np.asarray(factors["Q"], dtype=float)
        R = np.asarray(factors["R"], dtype=float)
        if Q.ndim != 2 or R.ndim != 2 or Q.shape[0] != A.shape[0] or R.shape[1] != A.shape[1]:
            return False
        if Q.shape[1] != R.shape[0] or Q.shape[1] > A.shape[0]:
            return False
        if not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        if not np.allclose(Q.T @ Q, np.eye(Q.shape[1]), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(np.tril(R, -1), 0.0, atol=1e-7):
            return False
        tolerance = 1e-6 * (1.0 + np.linalg.norm(A))
        return np.linalg.norm(Q @ R - A) <= tolerance
    except Exception:
        return False
