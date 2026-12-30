import numpy as np
from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
    except Exception:
        return False

    try:
        if coefficients.ndim != 1 or roots.ndim != 1 or not np.isfinite(coefficients).all():
            return False
        nonzero = np.nonzero(coefficients)[0]
        if nonzero.size == 0:
            return False
        degree = len(coefficients) - 1 - int(nonzero[0])
        if roots.shape[0] != degree or not np.isfinite(roots).all():
            return False
        if degree == 0:
            return True
        reference = np.roots(coefficients[nonzero[0]:])
        cost = np.abs(reference[:, None] - roots[None, :])
        row, col = linear_sum_assignment(cost)
        if np.any(cost[row, col] > 1e-6 * (1.0 + np.abs(reference))):
            return False
        monotone_ascending = True
        monotone_descending = True
        previous = roots[0]
        for current in roots[1:]:
            if current.real < previous.real - 1e-8 * (1.0 + abs(previous.real)):
                monotone_ascending = False
            if current.real > previous.real + 1e-8 * (1.0 + abs(previous.real)):
                monotone_descending = False
            if abs(current.real - previous.real) <= 1e-8 * (1.0 + abs(previous.real)):
                if current.imag < previous.imag - 1e-8 * (1.0 + abs(previous.imag)):
                    monotone_ascending = False
                if current.imag > previous.imag + 1e-8 * (1.0 + abs(previous.imag)):
                    monotone_descending = False
            previous = current
        return monotone_ascending or monotone_descending
    except Exception:
        return False
