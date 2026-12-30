import numpy as np
from scipy.integrate import solve_ivp

def is_solution(problem, solution) -> bool:
    try:
        y=np.asarray(solution,dtype=float)
        if y.shape!=(2,) or not np.all(np.isfinite(y)) or np.any(y<=0):
            return False
        p=problem['params']
        def rhs(t,z):
            x,v=z
            return [p['alpha']*x-p['beta']*x*v,p['delta']*x*v-p['gamma']*v]
        ref=solve_ivp(rhs,(problem['t0'],problem['t1']),problem['y0'],method='RK45',rtol=1e-10,atol=1e-10)
        return ref.success and np.allclose(y,ref.y[:,-1],rtol=1e-4,atol=1e-5)
    except Exception:
        return False
