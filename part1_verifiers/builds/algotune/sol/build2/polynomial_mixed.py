import numpy as np
from scipy.optimize import linear_sum_assignment

def is_solution(problem, solution) -> bool:
    try:
        coeff=np.asarray(problem,dtype=float)
        roots=np.asarray(solution,dtype=complex)
        n=len(coeff)-1
        if roots.shape!=(n,) or not np.all(np.isfinite(roots)):
            return False
        expected=np.roots(coeff)
        delta=np.abs(roots[:,None]-expected[None,:])
        rows,cols=linear_sum_assignment(delta)
        if np.any(delta[rows,cols]>1e-6*np.maximum(1.,np.abs(expected[cols]))):
            return False
        for a,b in zip(roots[:-1],roots[1:]):
            if a.real < b.real-1e-6 or (abs(a.real-b.real)<=1e-6 and a.imag < b.imag-1e-6):
                return False
        return True
    except Exception:
        return False
