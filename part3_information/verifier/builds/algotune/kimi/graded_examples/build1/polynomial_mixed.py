import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        expected = np.roots(coefficients)
        expected = np.asarray(sorted(expected, key=lambda z: (z.real, z.imag), reverse=True))
        if roots.shape != expected.shape or not np.all(np.isfinite(roots)):
            return False
        return bool(np.allclose(roots, expected, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
