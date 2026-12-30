import numpy as np
from scipy.linalg import sqrtm

def is_solution(problem, solution) -> bool:
    try:
        a=np.asarray(problem['matrix'],dtype=complex); x=np.asarray(solution['sqrtm']['X'],dtype=complex)
        if x.shape!=a.shape or not np.all(np.isfinite(x)): return False
        ref=sqrtm(a)
        scale=max(1.,np.linalg.norm(ref,ord='fro'))
        return bool(np.linalg.norm(x-ref,ord='fro')<=1e-6*scale and np.linalg.norm(x@x-a,ord='fro')<=1e-6*max(1.,np.linalg.norm(a,ord='fro')))
    except Exception: return False
