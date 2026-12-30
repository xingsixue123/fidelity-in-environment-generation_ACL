import numpy as np
from scipy.integrate import solve_ivp

def is_solution(problem, solution) -> bool:
    try:
        v=np.asarray(solution,dtype=float)
        if v.shape!=(2,) or not np.all(np.isfinite(v)) or np.any(v<=0): return False
        p=problem['params']; a,b,d,g=[float(p[k]) for k in ('alpha','beta','delta','gamma')]
        def f(t,z):
            x,y=z; return [a*x-b*x*y,d*x*y-g*y]
        r=solve_ivp(f,(problem['t0'],problem['t1']),problem['y0'],rtol=1e-10,atol=1e-10)
        return bool(r.success and np.allclose(v,r.y[:,-1],rtol=2e-5,atol=2e-6))
    except Exception: return False
