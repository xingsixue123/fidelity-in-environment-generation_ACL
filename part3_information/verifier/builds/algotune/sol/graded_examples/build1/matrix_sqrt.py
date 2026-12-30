
import numpy as np
from scipy.linalg import sqrtm
def _check(problem,solution):
    a=np.asarray(problem['matrix'],dtype=complex); x=np.asarray(solution['sqrtm']['X'],dtype=complex)
    if x.shape!=a.shape or not np.isfinite(x).all(): return False
    ref=sqrtm(a)
    return bool(np.linalg.norm(x-ref,ord='fro')<=1e-6*max(1.,np.linalg.norm(ref,ord='fro')) and np.linalg.norm(x@x-a,ord='fro')<=1e-6*max(1.,np.linalg.norm(a,ord='fro')))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
