
import numpy as np
def _check(problem,solution):
    a=np.asarray(problem['matrix'],dtype=float); n=len(a); z=solution['LU']
    p=np.asarray(z['P'],dtype=float); l=np.asarray(z['L'],dtype=float); u=np.asarray(z['U'],dtype=float)
    if any(v.shape!=(n,n) or not np.isfinite(v).all() for v in (p,l,u)): return False
    if not (np.allclose(p.sum(axis=0),1,atol=1e-8) and np.allclose(p.sum(axis=1),1,atol=1e-8) and np.allclose(p,np.round(p),atol=1e-8)): return False
    if not np.allclose(l,np.tril(l),atol=1e-8) or not np.allclose(np.diag(l),1,atol=1e-8) or not np.allclose(u,np.triu(u),atol=1e-8): return False
    return bool(np.linalg.norm(a-p@l@u,ord='fro')<=1e-6*max(1.,np.linalg.norm(a,ord='fro')))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
