import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        m,n = A.shape
        obj = solution['QR']
        Q,R = (np.asarray(obj[k], dtype=float) for k in ('Q','R'))
        k = Q.shape[1]
        if Q.shape[0] != m or R.shape != (k,n) or k != min(m,n) or not np.all(np.isfinite(Q)) or not np.all(np.isfinite(R)):
            return False
        return (np.allclose(Q.T@Q, np.eye(k), atol=1e-7, rtol=0)
                and np.allclose(R, np.triu(R), atol=1e-7*max(1,np.linalg.norm(A)), rtol=0)
                and np.linalg.norm(A-Q@R) <= 1e-7*max(1,np.linalg.norm(A)))
    except Exception:
        return False
