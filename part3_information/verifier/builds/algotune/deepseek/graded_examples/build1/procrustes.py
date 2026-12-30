"""Validator for the orthogonal Procrustes task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or B.shape != A.shape:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict):
            return False
        G = np.asarray(solution.get("solution"), dtype=float)
        if G.shape != (n, n):
            return False
        if not np.all(np.isfinite(G)):
            return False

        if np.max(np.abs(G.T @ G - np.eye(n))) > 1e-6:
            return False
        if np.max(np.abs(G @ G.T - np.eye(n))) > 1e-6:
            return False

        M = B @ A.T
        U, _, Vt = np.linalg.svd(M)
        Gref = U @ Vt
        obj_g = float(np.sum((G @ A - B) ** 2))
        obj_ref = float(np.sum((Gref @ A - B) ** 2))
        if obj_g > obj_ref + 1e-6 * max(1.0, obj_ref):
            return False
        return True
    except Exception:
        return False
