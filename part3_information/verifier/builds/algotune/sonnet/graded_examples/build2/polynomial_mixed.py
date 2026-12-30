import contextlib

import numpy as np

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None

_RTOL = 1e-6
_ATOL = 1e-12


def _single_thread():
    # the reference computes np.roots with single threaded BLAS (results of eig are thread dependent for big n)
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float)
        if coeffs.ndim != 1 or coeffs.size < 2 or not np.all(np.isfinite(coeffs)):
            return False
        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiuc":
            return False
        z = a.astype(np.complex128)

        with _single_thread():
            ref = np.roots(coeffs)
        ref = np.asarray(sorted(ref, key=lambda w: (w.real, w.imag), reverse=True), dtype=np.complex128)
        if z.ndim != 1 or z.shape != ref.shape or not np.all(np.isfinite(z)):
            return False
        n = ref.size
        if n == 0:
            return True

        # sorted in descending order by real part, then imaginary part (ties up to rounding noise)
        if n > 1:
            re, im = z.real, z.imag
            tol = 1e-9 * np.maximum(1.0, np.abs(re[:-1]))
            dre = re[:-1] - re[1:]
            if np.any(dre < -tol):
                return False
            tie = np.abs(dre) <= tol
            if np.any(tie & (im[:-1] < im[1:] - 1e-9 * np.maximum(1.0, np.abs(im[:-1])))):
                return False

        # same multiset of roots as the reference (relative error <= 1e-6 root by root)
        from scipy.optimize import linear_sum_assignment
        C = np.abs(z[:, None] - ref[None, :])
        r, c = linear_sum_assignment(C)
        err = np.abs(z[r] - ref[c])
        if np.any(err > _RTOL * np.abs(ref[c]) + _ATOL):
            return False
        return True
    except Exception:
        return False
