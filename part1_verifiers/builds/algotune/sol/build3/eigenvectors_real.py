import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        if np.asarray(solution[0]).dtype.kind not in 'biuf' or np.asarray(solution[1]).dtype.kind not in 'biuf':
            return False
        vals = np.asarray(solution[0], dtype=float)
        vecs = np.asarray(solution[1], dtype=float)
        if vals.shape != (n,) or vecs.shape != (n, n) or not (np.isfinite(vals).all() and np.isfinite(vecs).all()):
            return False
        scale = max(1.0, np.linalg.norm(A, ord=2))
        return (np.all(np.diff(vals) <= 1e-7 * scale)
                and np.allclose(vecs @ vecs.T, np.eye(n), atol=1e-6, rtol=1e-6)
                and np.linalg.norm((A @ vecs.T - vecs.T * vals), ord='fro') <= 1e-6 * scale * max(1, n))
    except Exception:
        return False
