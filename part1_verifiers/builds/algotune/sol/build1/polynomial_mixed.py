import numpy as np
from scipy.optimize import linear_sum_assignment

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
        a=np.asarray(problem,dtype=float); n=len(a)-1; roots=np.asarray(solution,dtype=complex)
        if roots.shape!=(n,) or not np.isfinite(roots).all(): return False
        ref=np.roots(a)
        cost=np.abs(roots[:,None]-ref[None,:]); i,j=linear_sum_assignment(cost)
        if np.max(cost[i,j]/np.maximum(1,np.abs(ref[j])))>1e-6: return False
        # Treat effectively tied real parts as interchangeable.
        for x,y in zip(roots[:-1],roots[1:]):
            tol=1e-6*max(1,abs(x),abs(y))
            if x.real < y.real-tol: return False
            if x.real == y.real and x.imag < y.imag-tol: return False
        return True
    except BaseException: return False
