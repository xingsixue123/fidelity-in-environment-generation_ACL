
import numpy as np
from scipy.integrate import solve_ivp
def _check(problem,solution):
    out=np.asarray(solution,dtype=float)
    if out.shape!=(3,) or not np.isfinite(out).all() or np.any(out< -1e-8): return False
    a,b,c=problem['k']
    def fun(t,y):
        x,z,v=y; return [-a*x+c*z*v,a*x-b*z*z-c*z*v,b*z*z]
    ref=solve_ivp(fun,[problem['t0'],problem['t1']],problem['y0'],method='Radau',rtol=1e-10,atol=1e-11).y[:,-1]
    return bool(np.allclose(out,ref,rtol=1e-3,atol=1e-8))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
