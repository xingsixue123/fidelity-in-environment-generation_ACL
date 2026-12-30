from contextlib import nullcontext

import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:  # pragma: no cover
    threadpool_limits = None


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or coefficients.size == 0:
            return False
        if not np.all(np.isfinite(coefficients)):
            return False

        try:
            with _single_thread_blas():
                computed = np.roots(coefficients)
        except Exception:
            return False

        ref = sorted(computed, key=lambda z: (z.real, z.imag), reverse=True)
        ref = np.asarray(ref, dtype=complex)
        if ref.ndim != 1:
            return False

        try:
            answer = np.asarray(solution, dtype=complex)
        except Exception:
            return False
        if answer.ndim != 1 or answer.shape != ref.shape:
            return False
        if not np.all(np.isfinite(answer)):
            return False

        denom = float(np.linalg.norm(ref)) + 1e-12
        error = float(np.linalg.norm(answer - ref)) / denom
        return error <= 1e-6
    except Exception:
        return False
