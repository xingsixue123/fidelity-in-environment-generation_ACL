import numpy as np
from scipy.linalg import sqrtm

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        X = np.asarray(solution['sqrtm']['X'], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        scale = max(1., np.linalg.norm(A,ord='fro'))
        if np.linalg.norm(X@X-A,ord='fro') > 1e-6*scale:
            return False
        expected = sqrtm(A)
        return bool(np.linalg.norm(X-expected,ord='fro') <= 1e-6 * max(1.,np.linalg.norm(expected,ord='fro')))
    except Exception:
        return False
