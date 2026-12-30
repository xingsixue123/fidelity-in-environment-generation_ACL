import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        Q = np.asarray(solution['QR']['Q'], dtype=float)
        R = np.asarray(solution['QR']['R'], dtype=float)
        n,m = A.shape
        k = min(n,m)
        if Q.shape != (n,k) or R.shape != (k,m) or not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        return bool(np.allclose(Q.T@Q, np.eye(k), atol=1e-6, rtol=1e-6) and
                    np.allclose(R, np.triu(R), atol=1e-7) and
                    np.linalg.norm(A-Q@R,ord='fro') <= 1e-6 * max(1.,np.linalg.norm(A,ord='fro')))
    except Exception:
        return False
