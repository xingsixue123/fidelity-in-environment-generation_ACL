import numpy as np
from sklearn.utils.extmath import randomized_svd

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        A=np.asarray(problem['matrix'],dtype=float); n,m=A.shape; k=int(problem['n_components'])
        U=np.asarray(solution['U'],dtype=float); S=np.asarray(solution['S'],dtype=float); V=np.asarray(solution['V'],dtype=float)
        if U.shape!=(n,k) or S.shape!=(k,) or V.shape!=(m,k) or not all(np.isfinite(x).all() for x in (U,S,V)): return False
        if np.any(S<0) or np.any(np.diff(S)>1e-6*max(1,np.max(S))): return False
        if not np.allclose(U.T@U,np.eye(k),atol=2e-5,rtol=0) or not np.allclose(V.T@V,np.eye(k),atol=2e-5,rtol=0): return False
        # Compare captured energy with the reference randomized approximation.
        n_iter=10 if problem.get('matrix_type')=='ill_conditioned' else 5
        Ur,s,Vtr=randomized_svd(A,n_components=k,n_iter=n_iter,random_state=42)
        captured=np.linalg.norm(U.T@A@V,'fro')**2
        optimum=np.linalg.norm(Ur.T@A@Vtr.T,'fro')**2
        if captured < optimum-0.015*max(1,optimum): return False
        scale=max(1,np.linalg.norm(A,'fro'))
        ref_res=max(np.linalg.norm(A@Vtr.T-Ur*s,'fro'),np.linalg.norm(A.T@Ur-Vtr.T*s,'fro'))
        limit=1.1*ref_res+1e-4*scale
        return bool(np.linalg.norm(A@V-U*S,'fro') <= limit and np.linalg.norm(A.T@U-V*S,'fro') <= limit)
    except BaseException: return False
