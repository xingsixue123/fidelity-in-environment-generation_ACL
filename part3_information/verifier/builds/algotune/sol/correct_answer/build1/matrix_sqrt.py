import numpy as np
from scipy.linalg import sqrtm

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        X = np.asarray(solution['sqrtm']['X'], dtype=complex)
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        scale=max(1,np.linalg.norm(A))
        if np.linalg.norm(X@X-A)>2e-6*scale:
            return False
        principal=sqrtm(A)
        return np.linalg.norm(X-principal)<=2e-6*max(1,np.linalg.norm(principal))
    except Exception:
        return False
