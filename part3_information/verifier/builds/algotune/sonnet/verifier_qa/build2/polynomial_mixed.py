"""Validator for the polynomial_mixed task (numpy only).

Reference: np.roots(coefficients) (single-threaded BLAS), sorted descending by (real, imag).  The answer (entries are
converted with numpy's complex conversion, so strings like '1+2j' are fine) must have the same length, be finite
and satisfy ||answer - ref||_2 / (||ref||_2 + 1e-12) <= 1e-6 position by position, i.e. the descending order is
enforced.  One concession to floating point noise: if the answer is itself sorted descending by (real, imag) in its
own numbers, roots whose real parts are tied up to 1e-9 in the reference may appear in any order.
"""
import warnings
from contextlib import nullcontext

import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:  # pragma: no cover
    threadpool_limits = None


def _single_thread():
    if threadpool_limits is None:
        return nullcontext()
    try:
        return threadpool_limits(limits=1)
    except Exception:
        return nullcontext()


def _to_complex_1d(x):
    if not (isinstance(x, (list, tuple)) or type(x) is np.ndarray):
        return None
    raw = np.asarray(x)
    if raw.dtype.kind not in 'iufcU':
        return None
    a = raw.astype(np.complex128)
    if a.ndim != 1 or not np.all(np.isfinite(a)):
        return None
    return a


def _rel_err(ans, ref):
    return float(np.linalg.norm(ans - ref) / (np.linalg.norm(ref) + 1e-12))


def _check(problem, solution):
    coeffs = np.array(problem, dtype=np.float64)
    if coeffs.ndim != 1 or coeffs.size < 2 or not np.all(np.isfinite(coeffs)):
        return False
    ans = _to_complex_1d(solution)
    if ans is None:
        return False
    with _single_thread():
        roots = np.roots(coeffs)
    ref = np.array(sorted(roots, key=lambda z: (z.real, z.imag), reverse=True), dtype=np.complex128)
    if ans.shape != ref.shape or not np.all(np.isfinite(ref)):
        return False
    if _rel_err(ans, ref) <= 1e-6:
        return True
    # tie concession: only for answers that are properly sorted according to their own values
    re, im = ans.real, ans.imag
    ok_sorted = np.all((re[:-1] > re[1:]) | ((re[:-1] == re[1:]) & (im[:-1] >= im[1:])))
    if not ok_sorted:
        return False
    tol = 1e-9 * max(1.0, float(np.max(np.abs(ref))))
    out = ans.copy()
    i = 0
    m = len(ref)
    while i < m:
        j = i
        while j + 1 < m and abs(ref[j + 1].real - ref[j].real) <= tol:
            j += 1
        if j > i:
            seg = ans[i:j + 1]
            out[i:j + 1] = seg[np.argsort(-seg.imag, kind='stable')]
        i = j + 1
    return _rel_err(out, ref) <= 1e-6


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
