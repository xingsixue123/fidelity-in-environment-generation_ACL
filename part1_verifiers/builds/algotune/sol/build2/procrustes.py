import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'],dtype=float)
        B = np.asarray(problem['B'],dtype=float)
        G = np.asarray(solution['solution'],dtype=float)
        n = A.shape[0]
        if A.shape != (n,n) or B.shape != (n,n) or G.shape != (n,n) or not np.all(np.isfinite(G)):
            return False
        if not np.allclose(G.T@G,np.eye(n),atol=1e-6,rtol=1e-6):
            return False
        s = np.linalg.svd(B@A.T,compute_uv=False)
        score = np.trace(G@(A@B.T))
        return bool(score >= s.sum() - 1e-6*max(1.,s.sum()))
    except Exception:
        return False
