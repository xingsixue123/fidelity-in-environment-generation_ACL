import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        if np.asarray(solution).dtype.kind not in 'biuf':
            return False
        w = np.asarray(solution, dtype=float)
        if w.shape != (X.shape[1],) or not np.isfinite(w).all():
            return False
        n = len(y)
        grad = X.T @ (X @ w - y) / n
        active = abs(w) > 1e-5
        violation = np.where(active, abs(grad + .1 * np.sign(w)), np.maximum(abs(grad)-.1, 0))
        return bool(np.max(violation) <= 2e-3)
    except Exception:
        return False
