import numpy as np
from scipy.integrate import solve_ivp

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
        out=np.asarray(solution,dtype=float)
        if out.shape!=(3,) or not np.isfinite(out).all() or np.any(out< -1e-9):return False
        k1,k2,k3=problem['k']
        def rhs(t,y):
            a,b,c=y;return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
        sol=solve_ivp(rhs,[problem['t0'],problem['t1']],problem['y0'],method='Radau',rtol=1e-11,atol=1e-9)
        return bool(sol.success and np.allclose(out,sol.y[:,-1],rtol=2e-5,atol=2e-9))
    except BaseException:return False
