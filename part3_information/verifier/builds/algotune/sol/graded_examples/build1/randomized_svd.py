
import numpy as np
from sklearn.utils.extmath import randomized_svd
def _check(problem,solution):
    a=np.asarray(problem['matrix'],dtype=float); n,m=a.shape; k=int(problem['n_components'])
    u=np.asarray(solution['U'],dtype=float); s=np.asarray(solution['S'],dtype=float); v=np.asarray(solution['V'],dtype=float)
    if u.shape!=(n,k) or s.shape!=(k,) or v.shape!=(m,k) or not np.isfinite(u).all() or not np.isfinite(s).all() or not np.isfinite(v).all(): return False
    if np.any(s<0) or np.any(np.diff(s)>1e-7) or not np.allclose(u.T@u,np.eye(k),atol=1e-5) or not np.allclose(v.T@v,np.eye(k),atol=1e-5): return False
    if not np.allclose(np.diag(u.T@a@v),s,rtol=1e-3,atol=1e-4*max(1.,s[0])): return False
    approximation=(u*s)@v.T; error=np.linalg.norm(a-approximation,ord='fro')
    iters=10 if problem.get('matrix_type')=='ill_conditioned' else 5
    ru,rs,rvt=randomized_svd(a,n_components=k,n_iter=iters,random_state=42)
    baseline=np.linalg.norm(a-(ru*rs)@rvt,ord='fro')
    return bool(error<=max(1.5*baseline,0.1*np.linalg.norm(a,ord='fro'))+1e-6)

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
