import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals = np.asarray(solution[0], dtype=float)
        vecs = np.asarray(solution[1], dtype=float)
        if vals.shape != (n,) or vecs.shape != (n, n) or not np.isfinite(vals).all() or not np.isfinite(vecs).all():
            return False
        scale = max(1.0, np.linalg.norm(A, ord=2))
        return bool(np.all(np.diff(vals) <= 1e-8 * scale)
                    and np.linalg.norm(vecs @ vecs.T - np.eye(n), ord=np.inf) <= 1e-6
                    and np.linalg.norm(A @ vecs.T - vecs.T * vals, ord=np.inf) <= 1e-5 * scale)
    except Exception:
        return False
