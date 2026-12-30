
import numpy as np
def _check(problem,solution):
    a=np.asarray(problem['A'],dtype=float); b=np.asarray(problem['B'],dtype=float); g=np.asarray(solution['solution'],dtype=float); n=len(a)
    if g.shape!=(n,n) or not np.isfinite(g).all() or not np.allclose(g.T@g,np.eye(n),atol=1e-6): return False
    s=np.linalg.svd(b@a.T,compute_uv=False)
    value=np.trace(g@a@b.T)
    return bool(value>=s.sum()-1e-6*max(1.,s.sum()))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
