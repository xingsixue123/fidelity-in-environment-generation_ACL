import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)) or isinstance(solution, (str, bytes)):
            return False
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        expected = np.roots(coefficients)
        expected = np.asarray(sorted(expected, key=lambda z: (z.real, z.imag), reverse=True))
        if roots.ndim != 1 or roots.shape != expected.shape or not np.all(np.isfinite(roots)):
            return False
        if not np.allclose(roots, expected, rtol=1e-6, atol=1e-8):
            return False
        ordered = sorted(roots.tolist(), key=lambda z: (z.real, z.imag), reverse=True)
        return bool(np.allclose(roots, np.asarray(ordered), rtol=0.0, atol=1e-10))
    except Exception:
        return False
