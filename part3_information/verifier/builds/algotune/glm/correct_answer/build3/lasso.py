import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float).ravel()
        coefficients = np.asarray(solution, dtype=float)
        alpha = float(problem.get("alpha", 0.1))
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or coefficients.ndim != 1 or coefficients.shape[0] != matrix.shape[1]:
            return False
        if target.shape[0] != matrix.shape[0] or alpha < 0:
            return False
        if not (np.isfinite(matrix).all() and np.isfinite(target).all() and np.isfinite(coefficients).all()):
            return False
        residual = target - matrix @ coefficients
        gradient = matrix.T @ residual / len(target)
        active = np.abs(coefficients) > 1e-10
        stationarity = gradient[active] - alpha * np.sign(coefficients[active])
        if np.any(np.abs(stationarity) > 1e-4 * (1.0 + alpha)):
            return False
        inactive = ~active
        if np.any(np.abs(gradient[inactive]) > alpha + 1e-4 * (1.0 + alpha)):
            return False
        return True
    except Exception:
        return False
