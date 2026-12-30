import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem['A'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        scale = 1.0 + float(np.max(np.abs(A))) if n else 1.0
        if np.max(np.abs(X - X.T)) > 1e-6 * scale:
            return False
        Xs = 0.5 * (X + X.T)
        eig = np.linalg.eigvalsh(Xs)
        if np.min(eig) < -1e-6 * scale:
            return False
        As = 0.5 * (A + A.T)
        a_eig = np.linalg.eigvalsh(As)
        # Unique projection onto the PSD cone.
        Xref = (np.linalg.eigh(As)[1] * np.maximum(a_eig, 0.0)) @ np.linalg.eigh(As)[1].T
        err = np.linalg.norm(Xs - Xref)
        return err <= 1e-6 * (1.0 + np.linalg.norm(As))
    except Exception:
        return False
