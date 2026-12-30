import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        x=np.asarray(problem['X'],dtype=float); y=np.asarray(problem['y'],dtype=float); w=np.asarray(solution,dtype=float)
        n,d=x.shape
        if w.shape!=(d,) or not np.all(np.isfinite(w)): return False
        g=x.T@(x@w-y)/n; alpha=.1
        # KKT residual, scaled to allow an iterative solver's normal stopping error.
        active=np.abs(w)>1e-5
        err=np.maximum(0.,np.abs(g)-alpha)
        if np.any(active): err[active]=np.abs(g[active]+alpha*np.sign(w[active]))
        return bool(np.max(err)<=3e-3 and np.linalg.norm(x@w-y)**2/(2*n)+alpha*np.linalg.norm(w,1)<=np.linalg.norm(y)**2/(2*n)+1e-6)
    except Exception: return False
