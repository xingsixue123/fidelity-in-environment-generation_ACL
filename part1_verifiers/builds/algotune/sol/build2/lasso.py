import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'],dtype=float)
        y = np.asarray(problem['y'],dtype=float)
        w = np.asarray(solution,dtype=float)
        n,d = X.shape
        if y.shape != (n,) or w.shape != (d,) or not np.all(np.isfinite(w)):
            return False
        g = X.T@(X@w-y)/n
        active = np.abs(w) > 1e-7
        kkt = np.where(active,np.abs(g+0.1*np.sign(w)),np.maximum(np.abs(g)-0.1,0))
        return bool(np.max(kkt) <= 2e-4)
    except Exception:
        return False
