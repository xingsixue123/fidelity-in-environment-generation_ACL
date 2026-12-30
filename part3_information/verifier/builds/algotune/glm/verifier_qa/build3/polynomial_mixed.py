import numpy as np
try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) or len(solution) != len(problem) - 1:
            return False
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or not np.all(np.isfinite(coefficients)):
            return False
        answer = np.asarray(solution, dtype=complex)
        if answer.shape != (len(problem) - 1,) or not np.all(np.isfinite(answer)):
            return False
        if threadpool_limits is None:
            computed_roots = np.roots(coefficients)
        else:
            with threadpool_limits(limits=1):
                computed_roots = np.roots(coefficients)
        reference = np.asarray(sorted(computed_roots, key=lambda z: (z.real, z.imag), reverse=True))
        reference = np.asarray(sorted(reference, key=lambda z: (z.real, z.imag), reverse=True))
        return float(np.linalg.norm(answer - reference)) <= 1e-6 * (float(np.linalg.norm(reference)) + 1e-12)
    except Exception:
        return False
