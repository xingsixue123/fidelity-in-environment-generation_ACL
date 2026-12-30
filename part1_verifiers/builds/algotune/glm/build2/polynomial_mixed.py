import numpy as np
from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or len(coefficients) < 1 or coefficients[0] == 0:
            return False
        roots = np.asarray(solution, dtype=complex)
        degree = len(coefficients) - 1
        if roots.shape != (degree,) or not np.all(np.isfinite(roots)):
            return False
        reference = np.roots(coefficients)
        distances = np.abs(roots[:, None] - reference[None, :])
        rows, columns = linear_sum_assignment(distances)
        tolerance = 1e-6 * (1.0 + np.abs(reference[columns]))
        return bool(np.all(distances[rows, columns] <= tolerance))
    except Exception:
        return False
