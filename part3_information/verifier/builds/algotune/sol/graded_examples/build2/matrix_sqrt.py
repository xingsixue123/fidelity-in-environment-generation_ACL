import numpy as np
from scipy.linalg import sqrtm


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        X = np.asarray(solution['sqrtm']['X'], dtype=complex)
        if X.shape != A.shape or not np.isfinite(X).all():
            return False
        ref = sqrtm(A)
        return bool(np.linalg.norm(X - ref, 'fro') <= 2e-6 * max(1.0, np.linalg.norm(ref, 'fro'))
                    and np.linalg.norm(X @ X - A, 'fro') <= 5e-6 * max(1.0, np.linalg.norm(A, 'fro')))
    except Exception:
        return False
