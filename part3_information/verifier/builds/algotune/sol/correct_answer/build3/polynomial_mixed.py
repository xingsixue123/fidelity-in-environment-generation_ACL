import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        c=np.asarray(problem,dtype=float); roots=np.asarray(solution,dtype=complex)
        n=len(c)-1
        if roots.shape!=(n,) or not np.all(np.isfinite(roots)) or c[0]==0: return False
        ref=np.roots(c)
        # Pair by minimal distance: near-equal real parts may swap order numerically.
        from scipy.optimize import linear_sum_assignment
        cost=np.abs(roots[:,None]-ref[None,:])
        i,j=linear_sum_assignment(cost)
        if np.any(cost[i,j]>1e-6*np.maximum(1.,np.abs(ref[j]))): return False
        for a,b in zip(roots[:-1],roots[1:]):
            if a.real < b.real-1e-7: return False
            if abs(a.real-b.real)<1e-7 and a.imag < b.imag-1e-7: return False
        return True
    except Exception: return False
