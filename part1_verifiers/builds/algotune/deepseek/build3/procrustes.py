"""Validator for the orthogonal Procrustes task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or B.shape != A.shape:
            return False
        n = A.shape[0]
        G = np.asarray(solution["solution"], dtype=float)
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False

        gram = G.T @ G
        if np.max(np.abs(gram - np.eye(n))) > 1e-6 * max(1.0, n):
            return False
        if np.max(np.abs(G @ G.T - np.eye(n))) > 1e-6 * max(1.0, n):
            return False

        M = B @ A.T
        U, _, Vt = np.linalg.svd(M)
        Gref = U @ Vt

        scale = max(1.0, float(np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2))
        user_obj = float(np.linalg.norm(G @ A - B) ** 2)
        ref_obj = float(np.linalg.norm(Gref @ A - B) ** 2)
        # Any orthogonal G has objective >= the optimum (reference).
        return user_obj <= ref_obj + 1e-6 * scale
    except Exception:
        return False
