import numpy as np
from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or len(coefficients) < 2 or not np.all(np.isfinite(coefficients)) or coefficients[0] == 0:
            return False
        expected = np.roots(coefficients)
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != len(expected):
            return False
        actual = np.asarray([complex(value) for value in solution], dtype=complex)
        if not np.all(np.isfinite(actual.real)) or not np.all(np.isfinite(actual.imag)):
            return False
        for left, right in zip(actual, actual[1:]):
            if left.real < right.real - 1e-8:
                return False
            if abs(left.real - right.real) <= 1e-8 and left.imag < right.imag - 1e-8:
                return False
        cost = np.abs(expected[None, :] - actual[:, None]) / np.maximum(1.0, np.abs(expected))[None, :]
        rows, cols = linear_sum_assignment(cost)
        return bool(np.all(cost[rows, cols] <= 1e-6))
    except Exception:
        return False
