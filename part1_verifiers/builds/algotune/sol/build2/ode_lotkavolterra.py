import numpy as np
from scipy.integrate import solve_ivp

def is_solution(problem, solution) -> bool:
    try:
        y = np.asarray(solution,dtype=float)
        if y.shape != (2,) or not np.all(np.isfinite(y)) or np.any(y <= 0):
            return False
        p=problem['params']
        def fun(t,z):
            x,v=z
            return [p['alpha']*x-p['beta']*x*v,p['delta']*x*v-p['gamma']*v]
        s=solve_ivp(fun,(problem['t0'],problem['t1']),problem['y0'],method='DOP853',rtol=2e-11,atol=1e-12)
        return bool(s.success and np.allclose(y,s.y[:,-1],rtol=2e-5,atol=2e-6))
    except Exception:
        return False
