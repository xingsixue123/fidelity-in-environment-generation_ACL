import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n,m = A.shape
        k = int(problem['n_components'])
        U,S,V = (np.asarray(solution[key], dtype=float) for key in ('U','S','V'))
        if U.shape != (n,k) or S.shape != (k,) or V.shape != (m,k) or any(not np.all(np.isfinite(z)) for z in (U,S,V)):
            return False
        if np.min(S) < -1e-8 or np.any(S[:-1] < S[1:]-1e-8):
            return False
        if not np.allclose(U.T@U, np.eye(k), atol=1e-5, rtol=0) or not np.allclose(V.T@V, np.eye(k), atol=1e-5, rtol=0):
            return False
        if np.linalg.norm(U.T@A@V-np.diag(S)) > 1e-3*max(1,np.linalg.norm(A)):
            return False
        total = np.linalg.norm(A)**2
        sing = np.linalg.svd(A, compute_uv=False)
        best_error = total - np.sum(sing[:k]**2)
        error = np.linalg.norm(A-(U*S)@V.T)**2
        # Randomized SVD is approximate; allow 5% of the optimal residual plus a small scale error.
        return error <= best_error*1.05 + 1e-5*max(1,total)
    except Exception:
        return False
