import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'X' not in solution:
            return False
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        scale = max(1.0, float(np.max(np.abs(A))))
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-7 * scale):
            return False
        ev = np.linalg.eigvalsh((X + X.T) / 2.0)
        if np.min(ev) < -1e-5 * scale:
            return False

        w, V = np.linalg.eigh((A + A.T) / 2.0)
        ref = (V * np.maximum(w, 0.0)) @ V.T
        return np.allclose(X, ref, rtol=1e-6, atol=1e-8)
    except Exception:
        return False
