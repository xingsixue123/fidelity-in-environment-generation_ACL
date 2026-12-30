import numpy as np
from scipy.linalg import sqrtm


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        X = np.asarray(solution['sqrtm']['X'], dtype=complex)
        n = A.shape[0]
        if A.shape != (n, n) or X.shape != A.shape or not (np.isfinite(X).all() and np.isfinite(A).all()):
            return False
        ref = sqrtm(A)
        scale = max(1, np.linalg.norm(ref))
        return (np.linalg.norm(X @ X - A) <= 1e-6 * max(1, np.linalg.norm(A))
                and np.linalg.norm(X - ref) <= 1e-6 * scale)
    except Exception:
        return False
