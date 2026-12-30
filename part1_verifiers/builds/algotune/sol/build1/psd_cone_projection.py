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
        A=np.asarray(problem['A'],dtype=float); X=np.asarray(solution['X'],dtype=float)
        if X.shape!=A.shape or not np.isfinite(X).all(): return False
        w,V=np.linalg.eigh(A); target=(V*np.maximum(w,0))@V.T
        return bool(np.linalg.norm(X-target,'fro') <= 2e-6*max(1,np.linalg.norm(A,'fro')))
    except BaseException: return False
