import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        w = np.asarray(solution, dtype=float).ravel()
        if X.ndim != 2 or y.shape != (X.shape[0],) or w.shape != (X.shape[1],):
            return False
        residual = X @ w - y
        gradient = X.T @ residual / len(y)
        alpha = 0.1
        at_zero = np.abs(w) <= 1e-7 * max(1, np.max(np.abs(w)))
        subgradient = np.sign(w)
        subgradient[at_zero] = np.clip(-gradient[at_zero] / alpha, -1, 1)
        stationarity = gradient + alpha * subgradient
        scale = max(1.0, float(np.max(np.abs(gradient))), np.max(np.abs(y)))
        return np.max(np.abs(stationarity)) <= 1e-5 * scale
    except Exception:
        return False
