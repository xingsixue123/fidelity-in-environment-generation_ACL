import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        A = np.asarray(problem, dtype=float)
        n = A.shape[0]
        w = np.asarray(solution[0], dtype=float)
        V = np.asarray(solution[1], dtype=float)
        if w.shape != (n,) or V.shape != (n,n) or not np.all(np.isfinite(w)) or not np.all(np.isfinite(V)):
            return False
        scale = max(1., np.linalg.norm(A, ord='fro'))
        return (np.all(w[:-1] >= w[1:] - 1e-8*scale)
                and np.allclose(V @ V.T, np.eye(n), atol=2e-6, rtol=0)
                and np.linalg.norm(A @ V.T - V.T*w, ord='fro') <= 2e-6*scale)
    except Exception:
        return False
