import numpy as np
from threadpoolctl import threadpool_limits


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        if coefficients.ndim != 1 or len(coefficients) < 2 or roots.shape != (len(coefficients) - 1,):
            return False
        if not np.all(np.isfinite(coefficients)) or not np.all(np.isfinite(roots)):
            return False
        with threadpool_limits(limits=1):
            computed = np.roots(coefficients)
        expected = np.asarray(sorted(computed, key=lambda value: (value.real, value.imag), reverse=True))
        scale = max(1.0, float(np.max(np.abs(roots), initial=0.0)))
        return bool(np.allclose(roots, expected, rtol=1e-6, atol=2e-6 * scale))
    except BaseException:
        return False
