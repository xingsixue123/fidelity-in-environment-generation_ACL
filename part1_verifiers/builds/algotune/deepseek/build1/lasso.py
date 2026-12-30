import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).reshape(-1)
        if X.ndim != 2 or X.shape[0] != y.size or not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
            return False
        w = np.asarray(solution, dtype=float).reshape(-1)
        if w.size != X.shape[1] or not np.all(np.isfinite(w)):
            return False
        alpha = 0.1
        grad = X.T @ (y - X @ w) / len(y)
        zero_tol = 1e-7 * max(1.0, float(np.max(np.abs(w), initial=0.0)))
        active = np.abs(w) > zero_tol
        tol = 1e-4 * max(1.0, alpha, float(np.max(np.abs(grad), initial=0.0)))
        if np.any(np.abs(grad[active] - alpha * np.sign(w[active])) > tol):
            return False
        if np.any(np.abs(grad[~active]) > alpha + tol):
            return False
        return True
    except Exception:
        return False
