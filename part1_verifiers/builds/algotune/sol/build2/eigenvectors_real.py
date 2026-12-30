import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals = np.asarray(solution[0], dtype=float)
        vecs = np.asarray(solution[1], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or vals.shape != (n,) or vecs.shape != (n, n) or not np.all(np.isfinite(vals)) or not np.all(np.isfinite(vecs)):
            return False
        scale = max(1., np.linalg.norm(A, ord=2))
        return bool(np.all(np.diff(vals) <= 1e-8 * scale) and
                    np.allclose(vecs @ vecs.T, np.eye(n), atol=1e-6, rtol=1e-6) and
                    np.linalg.norm(A @ vecs.T - vecs.T * vals, ord='fro') <= 1e-6 * scale * max(1., np.sqrt(n)))
    except Exception:
        return False
