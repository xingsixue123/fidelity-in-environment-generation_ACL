
import numpy as np
def _check(problem,solution):
    a=np.asarray(problem['matrix'],dtype=float); m,n=a.shape; k=min(m,n); z=solution['QR']
    q=np.asarray(z['Q'],dtype=float); r=np.asarray(z['R'],dtype=float)
    if q.shape!=(m,k) or r.shape!=(k,n) or not np.isfinite(q).all() or not np.isfinite(r).all(): return False
    return bool(np.allclose(q.T@q,np.eye(k),rtol=0,atol=1e-6) and np.allclose(r,np.triu(r),rtol=0,atol=1e-7) and np.linalg.norm(q@r-a,ord='fro')<=1e-6*max(1.,np.linalg.norm(a,ord='fro')))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
