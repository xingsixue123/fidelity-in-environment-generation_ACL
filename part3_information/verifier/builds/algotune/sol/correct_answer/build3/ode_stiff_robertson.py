import numpy as np
from scipy.integrate import solve_ivp

def is_solution(problem, solution) -> bool:
    try:
        v=np.asarray(solution,dtype=float)
        if v.shape!=(3,) or not np.all(np.isfinite(v)) or np.any(v < -1e-10): return False
        k1,k2,k3=problem['k']
        def f(t,z):
            a,b,c=z; return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
        r=solve_ivp(f,(problem['t0'],problem['t1']),problem['y0'],method='Radau',rtol=1e-11,atol=1e-9)
        return bool(r.success and np.allclose(v,r.y[:,-1],rtol=2e-5,atol=2e-8))
    except Exception: return False
