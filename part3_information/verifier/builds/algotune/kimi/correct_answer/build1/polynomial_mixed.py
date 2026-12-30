import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        if coefficients.ndim != 1 or roots.ndim != 1 or len(coefficients) < 2:
            return False
        if len(roots) != len(coefficients) - 1 or not np.all(np.isfinite(roots)):
            return False
        expected = np.roots(coefficients)
        expected = expected[np.lexsort((expected.imag, expected.real))][::-1]
        if not np.allclose(roots, expected, rtol=1e-6, atol=1e-8):
            return False
        order = np.lexsort((roots.imag, roots.real))[::-1]
        return bool(np.array_equal(order, np.arange(len(roots))))
    except Exception:
        return False
