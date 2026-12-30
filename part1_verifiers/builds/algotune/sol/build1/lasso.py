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
        X=np.asarray(problem['X'],dtype=float); y=np.asarray(problem['y'],dtype=float); w=np.asarray(solution,dtype=float)
        n,d=X.shape
        if w.shape!=(d,) or not np.isfinite(w).all(): return False
        residual=X@w-y; gradient=X.T@residual/n; alpha=0.1
        # KKT conditions imply global optimality for this convex problem.
        active=np.abs(w)>1e-6
        if np.any(np.abs(gradient[active]+alpha*np.sign(w[active]))>5e-4): return False
        return bool(np.all(np.abs(gradient[~active])<=alpha+5e-4))
    except BaseException: return False
