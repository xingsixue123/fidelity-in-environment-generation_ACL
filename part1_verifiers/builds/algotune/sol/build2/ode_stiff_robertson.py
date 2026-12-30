import numpy as np
from scipy.integrate import solve_ivp

def is_solution(problem, solution) -> bool:
    try:
        y=np.asarray(solution,dtype=float)
        if y.shape!=(3,) or not np.all(np.isfinite(y)) or np.any(y < -1e-9):
            return False
        k1,k2,k3=problem['k']
        def fun(t,z):
            a,b,c=z
            return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
        s=solve_ivp(fun,(problem['t0'],problem['t1']),problem['y0'],method='Radau',rtol=1e-10,atol=1e-12)
        return bool(s.success and np.allclose(y,s.y[:,-1],rtol=1e-5,atol=1e-7))
    except Exception:
        return False
