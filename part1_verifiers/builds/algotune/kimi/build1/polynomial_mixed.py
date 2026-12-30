import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        if coefficients.ndim != 1 or len(coefficients) < 2 or coefficients[0] == 0:
            return False
        if roots.shape != (len(coefficients) - 1,) or not np.all(np.isfinite(coefficients)) or not np.all(np.isfinite(roots)):
            return False
        expected = np.asarray(sorted(np.roots(coefficients), key=lambda root: (root.real, root.imag), reverse=True))
        return bool(np.allclose(roots, expected, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
