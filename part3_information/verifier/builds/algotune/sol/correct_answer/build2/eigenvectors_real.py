import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem, dtype=float)
        n = a.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        if values.shape != (n,) or vectors.shape != (n, n) or not (np.isfinite(values).all() and np.isfinite(vectors).all()):
            return False
        scale = max(1.0, np.linalg.norm(a, ord=2))
        return bool(np.all(np.diff(values) <= 1e-7 * scale)
                    and np.allclose(vectors @ vectors.T, np.eye(n), rtol=0, atol=1e-6)
                    and np.linalg.norm(a @ vectors.T - vectors.T * values, ord='fro') <= 1e-6 * scale * max(1, n))
    except BaseException:
        return False
