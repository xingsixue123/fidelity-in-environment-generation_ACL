import numpy as np
from scipy.optimize import linear_sum_assignment

def is_solution(problem, solution) -> bool:
    try:
        expected=np.roots(np.asarray(problem,dtype=float))
        roots=np.asarray(solution,dtype=complex)
        if roots.shape!=(len(expected),) or not np.all(np.isfinite(roots)):
            return False
        # Match roots as a multiset; require ordering except among numerically tied roots.
        cost=np.abs(roots[:,None]-expected[None,:])
        rows,cols=linear_sum_assignment(cost)
        if np.any(cost[rows,cols] > 1e-6*np.maximum(1,np.abs(expected[cols]))):
            return False
        tol=1e-6*max(1,np.max(np.abs(expected))) if len(expected) else 1e-6
        for a,b in zip(roots[:-1],roots[1:]):
            if a.real < b.real-tol or (abs(a.real-b.real)<=tol and a.imag < b.imag-tol):
                return False
        return True
    except Exception:
        return False
