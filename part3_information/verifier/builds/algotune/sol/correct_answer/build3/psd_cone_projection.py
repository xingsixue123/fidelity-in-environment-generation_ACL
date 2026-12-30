import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        a=np.asarray(problem['A'],dtype=float); x=np.asarray(solution['X'],dtype=float)
        if x.shape != a.shape or not np.all(np.isfinite(x)): return False
        w,v=np.linalg.eigh(a); ref=(v*np.maximum(w,0))@v.T
        return bool(np.linalg.norm(x-ref,ord='fro')<=1e-6*max(1.,np.linalg.norm(ref,ord='fro')))
    except Exception: return False
