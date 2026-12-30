
import numpy as np
def _check(problem,solution):
    x=np.asarray(problem['X'],dtype=float); k=int(problem['n_components']); d=x.shape[1]
    v=np.asarray(solution,dtype=float)
    if v.shape!=(k,d) or not np.isfinite(v).all() or not np.allclose(v@v.T,np.eye(k),atol=1e-6): return False
    x=x-x.mean(axis=0); gram=x.T@x; vals=np.linalg.eigvalsh(gram)[::-1][:k]
    captured=np.einsum('ij,jk,ik->i',v,gram,v)
    return bool(np.allclose(captured,vals,rtol=1e-5,atol=1e-4*max(1.,vals[0])))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
