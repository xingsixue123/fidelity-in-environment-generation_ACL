import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        submitted = np.asarray(solution, dtype=complex).ravel()
        if coefficients.ndim != 1 or len(coefficients) < 2:
            return False
        if submitted.shape != (len(coefficients) - 1,):
            return False
        if np.any(coefficients[1:] != 0) and coefficients[0] == 0:
            return False
        expected = np.roots(coefficients)
        if not np.all(np.isfinite(submitted)):
            return False
        order_real = np.lexsort((submitted.imag, -submitted.real))
        submitted = submitted[order_real]
        reference_order = np.lexsort((expected.imag, -expected.real))
        expected = expected[reference_order]
        relative = np.abs(submitted - expected) / np.maximum(1, np.abs(expected))
        return np.max(relative) <= 2e-6
    except Exception:
        return False
