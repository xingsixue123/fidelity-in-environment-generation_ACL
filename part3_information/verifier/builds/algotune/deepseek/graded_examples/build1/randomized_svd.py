"""Validator for the randomized (approximate) SVD task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        k = int(problem["n_components"])
        if k <= 0 or k > min(n, m):
            return False
        if not isinstance(solution, dict):
            return False
        U = np.asarray(solution.get("U"), dtype=float)
        S = np.asarray(solution.get("S"), dtype=float)
        V = np.asarray(solution.get("V"), dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False
        if np.any(S < -1e-8):
            return False
        s_scale = max(1.0, float(np.max(np.abs(S))))
        if np.any(S[:-1] < S[1:] - 1e-6 * s_scale):
            return False

        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-4:
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > 1e-4:
            return False

        rec = U @ np.diag(S) @ V.T
        norm_A = max(1e-12, float(np.linalg.norm(A)))
        rec_err = float(np.linalg.norm(A - rec)) / norm_A
        if rec_err > 0.15:
            return False
        rec_norm = float(np.linalg.norm(rec)) / norm_A
        if rec_norm > 1.001 or rec_norm < 0.5:
            return False
        return True
    except Exception:
        return False
