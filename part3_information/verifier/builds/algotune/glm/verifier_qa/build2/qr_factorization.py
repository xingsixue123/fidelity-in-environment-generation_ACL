import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        inner = solution.get("QR")
        if not isinstance(inner, dict):
            return False
        Q, R = inner.get("Q"), inner.get("R")
        if not is_matrix(Q, A.shape[0], min(A.shape)) or not is_matrix(R, min(A.shape), A.shape[1]):
            return False
        Q, R = np.asarray(Q, dtype=float), np.asarray(R, dtype=float)
        if not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        if np.max(np.abs(Q.T @ Q - np.eye(Q.shape[1]))) > 1e-6:
            return False
        if np.max(np.abs(np.tril(R[: Q.shape[1], : Q.shape[1]], -1))) > 1e-6:
            return False
        return bool(np.allclose(Q @ R, A, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
