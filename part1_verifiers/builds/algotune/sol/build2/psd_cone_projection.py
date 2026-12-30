import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != A.shape or X.ndim != 2 or X.shape[0] != X.shape[1] or not np.all(np.isfinite(X)):
            return False
        w,V = np.linalg.eigh((A+A.T)/2)
        expected = (V * np.maximum(w,0)) @ V.T
        scale = max(1., np.linalg.norm(A,ord='fro'))
        return bool(np.linalg.norm(X-X.T,ord='fro') <= 1e-7*scale and
                    np.linalg.norm(X-expected,ord='fro') <= 1e-6*scale)
    except Exception:
        return False
