import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        t=solution['LU']; a=np.asarray(problem['matrix'],dtype=float); n=len(a)
        p=np.asarray(t['P'],dtype=float); l=np.asarray(t['L'],dtype=float); u=np.asarray(t['U'],dtype=float)
        if any(x.shape != (n,n) or not np.all(np.isfinite(x)) for x in (p,l,u)): return False
        tol=1e-7*max(1.,np.linalg.norm(a,ord='fro'))
        return bool(np.allclose(p, np.round(p), atol=1e-8) and np.all((p>=-1e-8)&(p<=1+1e-8)) and np.allclose(p.sum(axis=0),1,atol=1e-8) and np.allclose(p.sum(axis=1),1,atol=1e-8) and np.all(np.abs(np.triu(l,1)) <= tol) and np.all(np.abs(np.diag(l)-1)<=tol) and np.all(np.abs(np.tril(u,-1))<=tol) and np.linalg.norm(p@l@u-a,ord='fro') <= tol)
    except Exception: return False
