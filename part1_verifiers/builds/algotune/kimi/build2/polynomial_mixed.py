import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        if coefficients.ndim != 1 or len(coefficients) < 2 or roots.shape != (len(coefficients) - 1,):
            return False
        if not np.all(np.isfinite(coefficients)) or not np.all(np.isfinite(roots)):
            return False
        expected = np.asarray(
            sorted(np.roots(coefficients), key=lambda z: (z.real, z.imag), reverse=True)
        )
        ordered = sorted(roots, key=lambda z: (z.real, z.imag), reverse=True)
        if not np.allclose(roots, ordered, rtol=0, atol=1e-12):
            return False
        return bool(np.allclose(roots, expected, rtol=1e-6, atol=1e-9))
    except BaseException:
        return False
