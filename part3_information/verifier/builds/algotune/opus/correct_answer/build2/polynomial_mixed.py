"""Validator for the polynomial_mixed task (all roots of a real polynomial, sorted by descending real part).

As the description states, a solution is valid if it agrees with the reference roots (numpy.roots, computed with
single-threaded BLAS exactly like the reference) within a relative error of 1e-6. Agreement is checked as a
multiset (optimal one-to-one matching), so near-ties in the sort order do not matter; separately the submitted
list itself must be sorted by descending real part (imaginary part descending for exactly equal real parts).
Roots may be complex or real Python/numpy numbers.
"""
import numbers
from contextlib import nullcontext

import numpy as np
from scipy.optimize import linear_sum_assignment

try:  # threadpoolctl ships with scikit-learn; the reference uses it to force single-threaded BLAS
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # pragma: no cover
    _threadpool_limits = None

_RTOL = 1e-6            # relative error per root (description)
_ATOL_REL = 1e-9        # absolute floor, relative to max(1, max |root|), for roots at / near zero
_SORT_TOL = 1e-9        # tolerance on the descending-real-part order, relative to max(1, max |root|)


def _single_thread():
    if _threadpool_limits is None:
        return nullcontext()
    return _threadpool_limits(limits=1)


def _as_complex_vector(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind in "biufc":
        a = a.astype(np.complex128)
    elif a.dtype.kind == "O":
        vals = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Complex):
                return None
            vals.append(complex(e))
        a = np.array(vals, dtype=np.complex128)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    coeffs = np.asarray(problem, dtype=np.float64)
    if coeffs.ndim != 1:
        return False
    with _single_thread():
        ref = np.roots(coeffs)
    s = _as_complex_vector(solution)
    if s is None or s.shape != ref.shape:
        return False
    m = s.size
    if m == 0:
        return True
    scale = max(1.0, float(np.max(np.abs(ref))))

    # sorted by descending real part (ties: descending imaginary part)
    re, im = s.real, s.imag
    if np.any(re[1:] > re[:-1] + _SORT_TOL * scale):
        return False
    tie = re[1:] == re[:-1]
    if np.any(tie & (im[1:] > im[:-1] + _SORT_TOL * scale)):
        return False

    # agreement with the reference roots (as a multiset)
    tol = _RTOL * np.abs(ref) + _ATOL_REL * scale
    ref_sorted = np.array(sorted(ref, key=lambda z: (z.real, z.imag), reverse=True))
    tol_sorted = _RTOL * np.abs(ref_sorted) + _ATOL_REL * scale
    if np.all(np.abs(s - ref_sorted) <= tol_sorted):
        return True
    D = np.abs(s[:, None] - ref[None, :])
    rows, cols = linear_sum_assignment(D)
    return bool(np.all(D[rows, cols] <= tol[cols]))
