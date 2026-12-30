import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        if m != n + 1 or not np.all(np.isfinite(A)):
            return False
        qr = solution['QR']
        if not isinstance(qr, dict):
            return False
        Q = np.asarray(qr['Q'], dtype=float)
        R = np.asarray(qr['R'], dtype=float)
        if Q.shape != (n, n) or R.shape != (n, m):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False
        scale = 1.0 + float(np.max(np.abs(Q)))
        if not np.allclose(Q.T @ Q, np.eye(n), atol=1e-5 * scale, rtol=0.0):
            return False
        rscale = 1.0 + float(np.max(np.abs(R)))
        for i in range(n):
            for j in range(i):
                if abs(R[i, j]) > 1e-5 * rscale:
                    return False
        err = np.linalg.norm(A - Q @ R)
        asca = 1.0 + np.linalg.norm(A)
        return err <= 1e-6 * asca * (1.0 + np.linalg.norm(R))
    except Exception:
        return False
