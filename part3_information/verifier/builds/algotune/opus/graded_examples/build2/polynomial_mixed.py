"""Validator for polynomial_mixed.

Solution: a list (or 1-D array) of exactly `degree` finite numbers (complex, real, or complex strings like "1+2j").
The target is the reference: numpy.roots(coefficients) computed with single-threaded BLAS (exactly as the task module;
for high degrees the computed roots depend on the exact floating-point computation, so the benchmark defines the
answer through the reference).  Checks:
  * order: descending by real part (a later real part may exceed an earlier one by at most 1e-6 * scale, so
    numerically tied real parts may come in either order); for exactly equal real parts, imaginary parts descending;
  * accuracy: after pairing the roots with the reference (position-wise, or by an optimal one-to-one matching if
    near-ties were ordered differently), ||roots - ref||_2 <= 1e-6 * ||ref||_2  (the 1e-6 relative error of the
    description).
"""
from contextlib import nullcontext

import numpy as np

_RTOL = 1e-6
_ORDER_TOL = 1e-6


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        return nullcontext()


def _reference(coeffs):
    with _single_thread():
        r = np.roots(coeffs)
    return np.array(sorted(r, key=lambda z: (z.real, z.imag), reverse=True), dtype=complex)


def _parse(sol):
    if sol is None or isinstance(sol, (str, bytes, dict, set)):
        return None
    a = np.asarray(sol)
    if a.ndim != 1:
        return None
    if a.dtype == object or a.dtype.kind in "US":
        out = np.empty(a.shape[0], dtype=complex)
        for i, v in enumerate(a):
            if isinstance(v, (bool, np.bool_)) or v is None:
                return None
            if isinstance(v, (str, np.str_)):
                v = complex(v.replace(" ", ""))
            elif isinstance(v, (int, float, complex, np.number)):
                v = complex(v)
            else:
                return None
            out[i] = v
        a = out
    elif a.dtype.kind not in "iufc":
        return None
    a = a.astype(complex)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    coeffs = [float(c) for c in problem]
    cand = _parse(solution)
    if cand is None:
        return False
    ref = _reference(coeffs)
    if cand.shape != ref.shape:
        return False
    if ref.size == 0:
        return True
    scale = max(1.0, float(np.max(np.abs(ref))))
    re, im = cand.real, cand.imag
    if np.any(re[1:] > re[:-1] + _ORDER_TOL * scale):
        return False
    eq = re[1:] == re[:-1]
    if np.any(eq & (im[1:] > im[:-1])):
        return False
    nref = float(np.linalg.norm(ref))
    tol = _RTOL * max(nref, 1e-300)
    if float(np.linalg.norm(cand - ref)) <= tol:
        return True
    from scipy.optimize import linear_sum_assignment
    D = np.abs(cand[:, None] - ref[None, :])
    ri, ci = linear_sum_assignment(D)
    return float(np.sqrt(np.sum(D[ri, ci] ** 2))) <= tol


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
