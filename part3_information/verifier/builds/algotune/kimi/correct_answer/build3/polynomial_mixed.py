import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution)
        if roots.dtype.kind not in "iufc":
            return False
        roots = roots.astype(complex, copy=False)
        if coefficients.ndim != 1 or roots.ndim != 1 or roots.size != coefficients.size - 1:
            return False
        if not np.all(np.isfinite(coefficients)) or not np.all(np.isfinite(roots)):
            return False
        expected = np.roots(coefficients)
        expected = np.asarray(sorted(expected, key=lambda value: (value.real, value.imag), reverse=True))
        ordering = sorted(roots, key=lambda value: (value.real, value.imag), reverse=True)
        if not np.array_equal(roots, np.asarray(ordering)):
            return False
        return bool(np.allclose(roots, expected, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
