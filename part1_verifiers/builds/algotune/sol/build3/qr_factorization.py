import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        m, n = A.shape
        if any(np.asarray(solution['QR'][k]).dtype.kind not in 'biuf' for k in ('Q', 'R')):
            return False
        Q = np.asarray(solution['QR']['Q'], dtype=float)
        R = np.asarray(solution['QR']['R'], dtype=float)
        if not (np.isfinite(Q).all() and np.isfinite(R).all()) or Q.ndim != 2 or R.ndim != 2:
            return False
        r = Q.shape[1]
        if Q.shape[0] != m or r < min(m, n) or r > m or R.shape != (r, n):
            return False
        tol = 1e-7
        return (np.allclose(Q.T @ Q, np.eye(r), atol=tol)
                and np.allclose(R, np.triu(R), atol=tol)
                and np.linalg.norm(Q @ R - A) <= tol * max(1, np.linalg.norm(A)))
    except Exception:
        return False
