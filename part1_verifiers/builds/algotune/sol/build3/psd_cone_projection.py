import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        if np.asarray(solution['X']).dtype.kind not in 'biuf':
            return False
        X = np.asarray(solution['X'], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or X.shape != A.shape or not np.isfinite(X).all():
            return False
        vals, vecs = np.linalg.eigh((A + A.T) / 2)
        ref = (vecs * np.maximum(vals, 0)) @ vecs.T
        return np.linalg.norm(X - ref) <= 1e-6 * max(1, np.linalg.norm(ref))
    except Exception:
        return False
