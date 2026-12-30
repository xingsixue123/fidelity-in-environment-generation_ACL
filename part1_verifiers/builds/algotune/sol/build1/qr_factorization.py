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
        A=np.asarray(problem['matrix'],dtype=float); n,m=A.shape
        z=solution['QR']; Q=np.asarray(z['Q'],dtype=float); R=np.asarray(z['R'],dtype=float)
        if Q.shape!=(n,n) or R.shape!=(n,m) or not (np.isfinite(Q).all() and np.isfinite(R).all()): return False
        if not np.allclose(Q.T@Q,np.eye(n),atol=1e-6,rtol=0): return False
        if not np.allclose(R,np.triu(R),atol=1e-7,rtol=0): return False
        return bool(np.linalg.norm(A-Q@R,'fro') <= 1e-6*max(1,np.linalg.norm(A,'fro')))
    except BaseException: return False
