import numpy as np
from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float).reshape(-1)
        if coefficients.size < 2 or not np.all(np.isfinite(coefficients)):
            return False
        degree = coefficients.size - 1

        roots = np.asarray(solution, dtype=np.complex128).reshape(-1)
        if roots.size != degree or not np.all(np.isfinite(roots)):
            return False

        tol = 1e-7 * max(1.0, float(np.max(np.abs(roots))))
        for i in range(degree - 1):
            if roots[i].real < roots[i + 1].real - tol:
                return False
            if abs(roots[i].real - roots[i + 1].real) <= tol and roots[i].imag < roots[i + 1].imag - tol:
                return False

        reference = np.roots(coefficients)
        order = sorted(range(len(reference)), key=lambda i: (reference[i].real, reference[i].imag), reverse=True)
        reference = reference[order]

        differences = np.abs(roots[:, None] - reference[None, :])
        limits = 1e-6 * np.maximum(1.0, np.abs(reference)[None, :]) + 1e-7
        normalized = differences / limits
        rows, columns = linear_sum_assignment(normalized)
        if np.any(normalized[rows, columns] > 1.0):
            return False
        return True
    except Exception:
        return False
