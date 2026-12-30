import numpy as np
from scipy.optimize import linear_sum_assignment


def _roots(value):
    arr = np.asarray(value)
    if arr.ndim != 1:
        return None
    try:
        roots = np.asarray([complex(item) for item in arr], dtype=complex)
    except Exception:
        return None
    if not np.all(np.isfinite(roots)):
        return None
    return roots


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or len(coefficients) < 2 or not np.all(np.isfinite(coefficients)):
            return False
        if coefficients[0] == 0:
            return False
        reference = np.asarray(np.roots(coefficients), dtype=complex)
        roots = _roots(solution)
        if roots is None or roots.shape != reference.shape:
            return False

        costs = np.abs(roots[:, None] - reference[None, :])
        rows, cols = linear_sum_assignment(costs)
        allowed = 1e-6 * np.maximum(1.0, np.abs(reference))[cols]
        if np.any(costs[rows, cols] > allowed):
            return False

        for i in range(len(roots) - 1):
            a, b = roots[i], roots[i + 1]
            real_tol = 1e-8 * max(1.0, abs(a.real), abs(b.real))
            if a.real < b.real - real_tol:
                return False
            imag_tol = 1e-8 * max(1.0, abs(a.imag), abs(b.imag))
            if abs(a.real - b.real) <= real_tol and a.imag < b.imag - imag_tol:
                return False
        return True
    except Exception:
        return False
