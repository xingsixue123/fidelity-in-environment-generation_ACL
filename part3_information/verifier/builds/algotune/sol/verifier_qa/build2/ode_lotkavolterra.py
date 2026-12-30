import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0=np.asarray(problem['y0'],dtype=float)
        ans=np.asarray(solution,dtype=float)
        if ans.shape != y0.shape or not np.isfinite(ans).all() or np.any(ans<0):
            return False
        p=problem['params']
        def rhs(t,y):
            x,z=y
            return [p['alpha']*x-p['beta']*x*z,p['delta']*x*z-p['gamma']*z]
        ref=solve_ivp(rhs,(problem['t0'],problem['t1']),y0,method='RK45',rtol=1e-10,atol=1e-10)
        return bool(ref.success and np.all(abs(ans-ref.y[:,-1]) <= 1e-8+1e-5*abs(ref.y[:,-1])))
    except Exception:
        return False
