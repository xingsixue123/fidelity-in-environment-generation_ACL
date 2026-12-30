
import numpy as np
def _check(problem, solution):
    a=np.asarray(problem,dtype=float); n=a.shape[0]
    if not isinstance(solution,(tuple,list)) or len(solution)!=2: return False
    w=np.asarray(solution[0],dtype=float); v=np.asarray(solution[1],dtype=float)
    if w.shape!=(n,) or v.shape!=(n,n) or not np.isfinite(w).all() or not np.isfinite(v).all(): return False
    if np.any(np.diff(w)>1e-7): return False
    scale=max(1.,np.linalg.norm(a,ord=2))
    return bool(np.allclose(v@v.T,np.eye(n),rtol=0,atol=1e-6) and np.linalg.norm(a@v.T-v.T*w,ord='fro')<=1e-6*scale*np.sqrt(n))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
