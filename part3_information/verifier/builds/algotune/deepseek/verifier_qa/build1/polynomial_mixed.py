from contextlib import nullcontext
import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or coefficients.size < 2 or not np.all(np.isfinite(coefficients)):
            return False
        with _single_thread_blas():
            computed = np.roots(coefficients)
        reference = np.asarray(sorted(computed, key=lambda z: (z.real, z.imag), reverse=True), dtype=complex)

        answer = np.asarray(solution, dtype=complex)
        if answer.shape != reference.shape or not np.all(np.isfinite(answer)):
            return False
        denominator = float(np.linalg.norm(reference)) + 1e-12
        return bool(float(np.linalg.norm(answer - reference)) / denominator <= 1e-6)
    except Exception:
        return False
