import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        a=np.asarray(problem['A'],dtype=float); b=np.asarray(problem['B'],dtype=float); g=np.asarray(solution['solution'],dtype=float); n=len(a)
        if g.shape!=(n,n) or not np.all(np.isfinite(g)): return False
        if np.linalg.norm(g.T@g-np.eye(n),ord='fro')>1e-6*max(1,n**.5): return False
        m=b@a.T; s=np.linalg.svd(m,compute_uv=False); got=np.trace(g@m.T)
        return bool(got >= s.sum()-1e-6*max(1.,s.sum()))
    except Exception: return False
