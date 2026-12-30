import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        m, n = A.shape
        Q = np.asarray(solution['QR']['Q'], dtype=float)
        R = np.asarray(solution['QR']['R'], dtype=float)
        k = min(m, n)
        if Q.shape != (m, k) or R.shape != (k, n) or not np.isfinite(Q).all() or not np.isfinite(R).all():
            return False
        return bool(np.linalg.norm(Q.T @ Q - np.eye(k), ord=np.inf) <= 1e-6
                    and np.max(abs(np.tril(R[:, :k], -1))) <= 1e-8
                    and np.linalg.norm(Q @ R - A, ord=np.inf) <= 1e-6 * max(1.0, np.linalg.norm(A, ord=np.inf)))
    except Exception:
        return False
