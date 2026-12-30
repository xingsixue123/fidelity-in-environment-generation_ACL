import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0=np.asarray(problem['y0'],dtype=float)
        ans=np.asarray(solution,dtype=float)
        if ans.shape != y0.shape or not np.isfinite(ans).all() or np.any(ans < -1e-10) or abs(ans.sum()-y0.sum()) > 5e-6:
            return False
        k1,k2,k3=problem['k']
        def rhs(t,y):
            a,b,c=y
            return [-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b]
        args=((problem['t0'],problem['t1']),y0)
        r=solve_ivp(rhs,*args,method='Radau',rtol=1e-11,atol=1e-9)
        b=solve_ivp(rhs,*args,method='BDF',rtol=5e-10,atol=1e-9)
        if not r.success or not b.success: return False
        rv,bv=r.y[:,-1],b.y[:,-1]
        close=np.all(abs(rv-bv) <= 5e-9+5e-6*abs(rv))
        rtol,atol=(3e-6,3e-9) if close else (1e-5,1e-8)
        return bool(np.all(abs(ans-rv) <= atol+rtol*abs(rv)) and np.all(abs(ans-bv) <= atol+rtol*abs(bv)))
    except Exception:
        return False
