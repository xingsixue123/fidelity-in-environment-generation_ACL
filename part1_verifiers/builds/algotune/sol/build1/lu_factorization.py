import numpy as np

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
        A=np.asarray(problem['matrix'],dtype=float); n=A.shape[0]
        z=solution['LU']; P=np.asarray(z['P'],dtype=float); L=np.asarray(z['L'],dtype=float); U=np.asarray(z['U'],dtype=float)
        if any(x.shape!=(n,n) or not np.isfinite(x).all() for x in (A,P,L,U)): return False
        if not (np.allclose(P, np.round(P),atol=1e-7,rtol=0) and np.all((np.round(P)==0)|(np.round(P)==1)) and np.allclose(P.sum(0),1,atol=1e-7) and np.allclose(P.sum(1),1,atol=1e-7)): return False
        if not np.allclose(L,np.tril(L),atol=1e-7,rtol=0) or not np.allclose(np.diag(L),1,atol=1e-7,rtol=0) or not np.allclose(U,np.triu(U),atol=1e-7,rtol=0): return False
        return bool(np.linalg.norm(A-P@L@U,'fro') <= 1e-6*max(1,np.linalg.norm(A,'fro')))
    except BaseException: return False
