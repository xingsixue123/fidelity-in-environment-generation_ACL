import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        m, n = A.shape
        d = solution['QR']
        Q, R = np.asarray(d['Q'], dtype=float), np.asarray(d['R'], dtype=float)
        if Q.shape != (m, m) or R.shape != (m, n) or not np.isfinite(Q).all() or not np.isfinite(R).all():
            return False
        return (np.max(abs(np.tril(R[:, :m], -1)), initial=0) <= 1e-6 and
                np.allclose(Q.T @ Q, np.eye(m), rtol=0, atol=1e-6) and
                np.allclose(Q @ R, A, rtol=0, atol=1e-6))
    except Exception:
        return False
