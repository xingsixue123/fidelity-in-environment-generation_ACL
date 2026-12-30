import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=float)
        q = np.asarray(solution['QR']['Q'], dtype=float)
        r = np.asarray(solution['QR']['R'], dtype=float)
        rows, cols = a.shape
        k = min(rows, cols)
        if q.shape != (rows, k) or r.shape != (k, cols) or not (np.isfinite(q).all() and np.isfinite(r).all()):
            return False
        scale = max(1, np.linalg.norm(a))
        return bool(np.allclose(q.T @ q, np.eye(k), atol=1e-6, rtol=0)
                    and np.linalg.norm(np.tril(r, -1)) <= 1e-7 * scale
                    and np.linalg.norm(q @ r - a) <= 1e-6 * scale)
    except BaseException:
        return False
