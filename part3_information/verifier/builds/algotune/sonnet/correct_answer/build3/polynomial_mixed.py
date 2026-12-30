"""Validator for polynomial_mixed: all roots of the real polynomial (coefficients in descending order), returned sorted
in descending order of real part.

Roots are matched one-to-one (optimal assignment) with the roots computed by numpy.roots; each matched root must agree
within  1e-6*|r| + 1e-9  plus a conditioning allowance  64*n*eps*sum|a_k||r|^k / |p'(r)|  (what any backward-stable
solver may legitimately differ by on ill-conditioned polynomials; capped at 1e-2*(1+|r|)).  The returned list must be
ordered by non-increasing real part (up to those tolerances; the order of conjugate roots with equal real part is not
checked)."""
import numpy as np


def _complex_vec(x):
    a = np.asarray(x)
    if a.dtype.kind in 'US':
        return None
    if a.dtype.kind == 'O':
        a = np.array([complex(v) for v in np.ravel(a)], dtype=np.complex128).reshape(a.shape)
    a = a.astype(np.complex128)
    return a


def is_solution(problem, solution) -> bool:
    try:
        from scipy.optimize import linear_sum_assignment
        c = np.asarray(problem, dtype=np.float64).ravel()
        if c.size == 0 or not np.all(np.isfinite(c)):
            return False
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        z = _complex_vec(solution)
        if z is None or z.ndim != 1 or not np.all(np.isfinite(z)):
            return False
        nz = np.flatnonzero(c)
        if nz.size == 0:
            return False
        a = c[nz[0]:]                       # strip leading zeros (as numpy.roots does)
        ref = np.roots(a)
        deg = len(a) - 1
        if len(ref) != deg:
            return False
        if z.shape[0] != deg:
            return False
        if deg == 0:
            return True
        eps = np.finfo(float).eps
        absr = np.abs(ref)
        S = np.polyval(np.abs(a), absr)
        D = np.abs(np.polyval(np.polyder(a), ref)) if deg >= 1 else np.ones(deg)
        cond = 64.0 * deg * eps * S / np.maximum(D, 1e-300)
        cond = np.minimum(cond, 1e-2 * (1.0 + absr))
        tol = 1e-6 * absr + 1e-9 + cond                       # per reference root
        dist = np.abs(z[:, None] - ref[None, :]) / tol[None, :]
        rows, cols = linear_sum_assignment(dist)
        if np.max(dist[rows, cols]) > 1.0:
            return False
        # matched tolerance for each returned root (rows are in order)
        tz = np.empty(deg)
        tz[rows] = tol[cols]
        # sorted by non-increasing real part (up to tolerance)
        re = z.real
        if deg > 1 and np.any(re[:-1] - re[1:] < -(tz[:-1] + tz[1:])):
            return False
        return True
    except Exception:
        return False
