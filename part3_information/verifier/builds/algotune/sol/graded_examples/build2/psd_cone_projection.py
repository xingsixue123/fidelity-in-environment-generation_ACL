import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != A.shape or not np.isfinite(X).all():
            return False
        vals, vecs = np.linalg.eigh(A)
        ref = (vecs * np.maximum(vals, 0)) @ vecs.T
        return bool(np.linalg.norm(X - ref, ord='fro') <= 1e-6 * max(1.0, np.linalg.norm(ref, ord='fro')))
    except Exception:
        return False
