import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['A'], dtype=float)
        b = np.asarray(problem['B'], dtype=float)
        g = np.asarray(solution['solution'], dtype=float)
        n = a.shape[0]
        if g.shape != (n, n) or not np.isfinite(g).all():
            return False
        if not np.allclose(g.T @ g, np.eye(n), atol=1e-6, rtol=0):
            return False
        singular = np.linalg.svd(b @ a.T, compute_uv=False)
        score = np.trace(g @ (b @ a.T).T)
        return bool(score >= singular.sum() - 1e-6 * max(1, singular.sum()))
    except BaseException:
        return False
