"""Validator for the polynomial_mixed task.

The description defines validity explicitly: the roots must agree with a reference solution within a relative
error tolerance of 1e-6, and be sorted in descending order of real part. The validator therefore
  * recomputes the reference roots with numpy.roots under single-threaded BLAS (exactly as the reference does),
  * requires a 1-D sequence of n = len(coeffs) - 1 finite numbers (complex or real),
  * requires the real parts to be non-increasing (slack 1e-6 * max(1, |re|), so conjugate pairs / numerically
    tied real parts may come in either order),
  * matches the roots to the reference roots as multisets (positional first, optimal assignment as fallback)
    and requires |z - w| <= 1e-6 |w| + 1e-12 max|w| for every matched pair.
Note: for degrees >= ~50 these polynomials are so ill-conditioned that numpy.roots itself is far from the
exact roots; the description's rule (agreement with the reference) is applied regardless.
"""
from contextlib import nullcontext

import numpy as np

REL_TOL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _single_thread_blas():
    # same helper as the task module: the reference computes np.roots with single-threaded BLAS
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        return nullcontext()


def _complex_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        flat = a.ravel().tolist()
        for v in flat:
            if isinstance(v, (str, bytes, bool, np.bool_)) or v is None:
                return None
        a = np.array([complex(v) for v in flat], dtype=np.complex128).reshape(a.shape)
    if a.dtype.kind not in "iufc":
        return None
    a = a.astype(np.complex128)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    coeffs = np.asarray(problem, dtype=np.float64)
    if coeffs.ndim != 1:
        return False
    z = _complex_array(solution)
    if z is None or z.ndim != 1:
        return False
    with _single_thread_blas():
        ref = np.roots(coeffs)
    ref = np.asarray(ref, dtype=np.complex128)
    n = ref.shape[0]
    if z.shape[0] != n:
        return False
    if n == 0:
        return True
    # sorted in descending order of real part
    re = z.real
    if np.any(re[1:] > re[:-1] + REL_TOL * np.maximum(1.0, np.abs(re[:-1]))):
        return False
    scale = float(np.max(np.abs(ref)))
    # positional comparison against the reference sorted the same way
    order = sorted(range(n), key=lambda i: (ref[i].real, ref[i].imag), reverse=True)
    ref_sorted = ref[order]
    tol = REL_TOL * np.abs(ref_sorted) + 1e-12 * scale
    if np.all(np.abs(z - ref_sorted) <= tol):
        return True
    # multiset matching (handles ties in the ordering)
    from scipy.optimize import linear_sum_assignment
    C = np.abs(z[:, None] - ref_sorted[None, :])
    r, c = linear_sum_assignment(C)
    return bool(np.all(C[r, c] <= tol[c]))
