import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        w,V = np.linalg.eigh((A+A.T)/2)
        expected = (V*np.maximum(w,0))@V.T
        return np.linalg.norm(X-expected) <= 1e-6*max(1,np.linalg.norm(A))
    except Exception:
        return False
