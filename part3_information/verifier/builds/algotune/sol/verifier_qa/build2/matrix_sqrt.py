import numpy as np
from scipy.linalg import sqrtm


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        rows = solution['sqrtm']['X']
        if not isinstance(rows, list):
            return False
        if not rows:
            try:
                sqrtm(A)
                return False
            except Exception:
                return True
        if any(not isinstance(row, list) for row in rows):
            return False
        X = np.asarray(rows, dtype=complex)
        if X.shape != A.shape or not np.isfinite(X).all():
            return False
        return np.allclose(X @ X, A, rtol=1e-5, atol=1e-8)
    except Exception:
        return False
