import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2:
            return False
        m, ncols = A.shape
        n = m  # task generates an n x (n+1) matrix
        if ncols != n + 1:
            return False
        if not isinstance(solution, dict) or 'QR' not in solution:
            return False
        qr = solution['QR']
        if not isinstance(qr, dict) or 'Q' not in qr or 'R' not in qr:
            return False
        Q = np.asarray(qr['Q'], dtype=float)
        R = np.asarray(qr['R'], dtype=float)
        if Q.shape != (n, n) or R.shape != (n, n + 1):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        scale = max(1.0, float(np.max(np.abs(A))))
        if not np.allclose(Q.T @ Q, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(np.tril(R, -1), 0.0, rtol=0.0, atol=1e-8 * scale):
            return False
        return np.allclose(Q @ R, A, rtol=1e-6, atol=1e-8 * scale)
    except Exception:
        return False
