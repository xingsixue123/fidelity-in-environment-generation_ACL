import numpy as np
from scipy.linalg import sqrtm

def is_solution(problem, solution) -> bool:
    try:
        A=np.asarray(problem['matrix'],dtype=complex); X=np.asarray(solution['sqrtm']['X'],dtype=complex)
        if X.shape!=A.shape or not np.isfinite(X).all(): return False
        scale=max(1,np.linalg.norm(A,'fro'))
        if np.linalg.norm(X@X-A,'fro')>2e-6*scale: return False
        principal=sqrtm(A)
        return bool(np.linalg.norm(X-principal,'fro') <= 2e-5*max(1,np.linalg.norm(principal,'fro')))
    except BaseException: return False
