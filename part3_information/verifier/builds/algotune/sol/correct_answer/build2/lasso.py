import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        w = np.asarray(solution, dtype=float)
        if w.shape != (x.shape[1],) or not np.isfinite(w).all():
            return False
        n = x.shape[0]
        alpha = 0.1
        residual = y - x @ w
        primal = np.dot(residual, residual) / (2 * n) + alpha * np.linalg.norm(w, 1)
        theta = residual / n
        violation = np.linalg.norm(x.T @ theta, np.inf)
        theta *= min(1.0, alpha / violation) if violation else 1.0
        dual = y @ theta - n * (theta @ theta) / 2
        return bool(primal - dual <= 1e-3 * max(1, primal))
    except BaseException:
        return False
