"""Validator for the projection onto the PSD cone task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict):
            return False
        X = np.asarray(solution.get("X"), dtype=float)
        if X.shape != (n, n):
            return False
        if not np.all(np.isfinite(X)):
            return False

        sym_scale = max(1.0, float(np.max(np.abs(X))))
        if float(np.max(np.abs(X - X.T))) > 1e-6 * sym_scale:
            return False

        As = 0.5 * (A + A.T)
        w, V = np.linalg.eigh(As)
        Xref = (V * np.maximum(w, 0.0)) @ V.T
        denom = max(1e-12, float(np.linalg.norm(Xref)))
        if float(np.linalg.norm(X - Xref)) > 1e-6 * denom:
            return False
        return True
    except Exception:
        return False
