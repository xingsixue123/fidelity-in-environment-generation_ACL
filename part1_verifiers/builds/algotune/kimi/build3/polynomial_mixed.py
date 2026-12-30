import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        reference = np.asarray(sorted(np.roots(coefficients), key=lambda value: (value.real, value.imag), reverse=True))
        if roots.ndim != 1 or roots.shape != reference.shape or not np.all(np.isfinite(roots)):
            return False
        for first, second in zip(roots[:-1], roots[1:]):
            if (first.real, first.imag) < (second.real, second.imag):
                return False
        return bool(np.allclose(roots, reference, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
