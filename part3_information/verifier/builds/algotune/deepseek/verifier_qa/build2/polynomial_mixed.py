"""Validator for the polynomial_mixed task."""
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


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float)
        if coeffs.ndim != 1 or coeffs.size == 0:
            return False
        if not np.all(np.isfinite(coeffs)):
            return False
        if not _is_seq(solution):
            return False
        try:
            ans = np.asarray(solution, dtype=complex)
        except Exception:
            return False
        if ans.ndim != 1:
            return False
        if not (np.all(np.isfinite(ans.real)) and np.all(np.isfinite(ans.imag))):
            return False
        with _single_thread_blas():
            roots = np.roots(coeffs)
        roots = sorted(roots, key=lambda z: (z.real, z.imag), reverse=True)
        ref = np.asarray(roots, dtype=complex)
        if ans.shape != ref.shape:
            return False
        if not (np.all(np.isfinite(ref.real)) and np.all(np.isfinite(ref.imag))):
            return False
        num = float(np.linalg.norm(ans - ref))
        den = float(np.linalg.norm(ref)) + 1e-12
        return num / den <= 1e-6
    except Exception:
        return False
