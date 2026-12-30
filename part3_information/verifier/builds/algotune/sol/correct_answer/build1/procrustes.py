import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        G = np.asarray(solution['solution'], dtype=float)
        n = A.shape[0]
        if G.shape != (n,n) or not np.all(np.isfinite(G)):
            return False
        M = B@A.T
        optimum = np.linalg.norm(A)**2 + np.linalg.norm(B)**2 - 2*np.linalg.svd(M,compute_uv=False).sum()
        achieved = np.linalg.norm(G@A-B)**2
        return (np.allclose(G.T@G, np.eye(n), atol=1e-6, rtol=0)
                and achieved <= optimum + 2e-6*max(1,np.linalg.norm(A)**2+np.linalg.norm(B)**2))
    except Exception:
        return False
