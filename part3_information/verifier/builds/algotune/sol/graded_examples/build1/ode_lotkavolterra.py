
import numpy as np
from scipy.integrate import solve_ivp
def _check(problem,solution):
    out=np.asarray(solution,dtype=float)
    if out.shape!=(2,) or not np.isfinite(out).all() or np.any(out<=0): return False
    p=problem['params']; a,b,d,g=(p[k] for k in ('alpha','beta','delta','gamma'))
    def fun(t,y):
        x,z=y; return [a*x-b*x*z,d*x*z-g*z]
    ref=solve_ivp(fun,[problem['t0'],problem['t1']],problem['y0'],rtol=1e-10,atol=1e-10).y[:,-1]
    return bool(np.allclose(out,ref,rtol=2e-3,atol=1e-5))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
