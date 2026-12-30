import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['n_components'])
        V = np.asarray(solution, dtype=float)
        if V.shape != (k,X.shape[1]) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V@V.T, np.eye(k), atol=1e-6, rtol=0):
            return False
        Xc = X-X.mean(axis=0)
        s = np.linalg.svd(Xc, compute_uv=False)
        target = np.sum(s[:k]**2)
        captured = np.linalg.norm(Xc@V.T)**2
        return captured >= target - 2e-6*max(1,np.linalg.norm(Xc)**2)
    except Exception:
        return False
