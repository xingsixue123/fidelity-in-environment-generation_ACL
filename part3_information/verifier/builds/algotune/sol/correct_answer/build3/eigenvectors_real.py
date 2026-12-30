import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2: return False
        a = np.asarray(problem, dtype=float); w = np.asarray(solution[0], dtype=float); v = np.asarray(solution[1], dtype=float)
        n = len(a)
        if a.shape != (n,n) or w.shape != (n,) or v.shape != (n,n) or not (np.all(np.isfinite(w)) and np.all(np.isfinite(v))): return False
        scale = max(1., np.linalg.norm(a, ord='fro'))
        return (np.all(np.diff(w) <= 1e-7*scale) and
                np.linalg.norm(v @ v.T - np.eye(n), ord='fro') <= 1e-6*max(1,n**.5) and
                np.linalg.norm(a @ v.T - v.T * w, ord='fro') <= 1e-6*scale and
                np.allclose(w, np.linalg.eigvalsh(a)[::-1], rtol=1e-6, atol=1e-7*scale))
    except Exception: return False
