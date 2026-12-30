"""Validator for the polynomial_mixed task.

Solution: the n roots (complex or real numbers) of the real polynomial, sorted in descending order of
real part.  Accepted iff the list has exactly n finite numeric entries, the real parts are
non-increasing (ties within 1e-9 may come in either order; the imaginary-part tie-break is therefore not
enforced) and EITHER
  (a) the roots match the reference np.roots result as a multiset (optimal one-to-one matching) with
      |z - w| <= 1e-6 * max(1, |w|)  -- the criterion stated in the description, OR
  (b) the roots are backward stable: the monic polynomial with exactly these roots, expanded in
      high-precision decimal arithmetic and scaled by the leading coefficient, differs from the given
      coefficients by at most 1e-10 in relative 2-norm.
(b) exists because for high degrees the roots are extremely ill-conditioned (np.roots itself is then
off from the true roots by >1e-6), so any other backward-stable double-precision root finder would fail
(a) although it is exactly as correct as the reference.  Double-precision companion/eigenvalue methods
give backward errors ~1e-15..1e-13; moving a single root by 1e-6 gives ~1e-6.
"""
import numbers
from decimal import Decimal, localcontext

import numpy as np

MATCH_RTOL = 1e-6
BACKWARD_TOL = 1e-10
SORT_TOL = 1e-9


def _complex_list(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iufc":
        return a.astype(np.complex128)
    if a.dtype.kind == "O":
        out = np.empty(n, dtype=np.complex128)
        for i, e in enumerate(a):
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Complex, np.number)):
                return None
            out[i] = complex(e)
        return out
    return None


def _match_ok(z, w):
    from scipy.optimize import linear_sum_assignment
    D = np.abs(z[:, None] - w[None, :])
    r, c = linear_sum_assignment(D)
    return bool(np.all(D[r, c] <= MATCH_RTOL * np.maximum(1.0, np.abs(w[c]))))


def _leja_order(z):
    """Leja ordering: keeps the coefficients of the partial products small (better conditioning)."""
    n = z.size
    order = [int(np.argmax(np.abs(z)))]
    used = np.zeros(n, dtype=bool)
    used[order[0]] = True
    logsum = np.zeros(n)
    last = z[order[0]]
    for _ in range(n - 1):
        d = np.abs(z - last)
        logsum += np.log(np.maximum(d, 1e-300))
        cand = np.where(used, -np.inf, logsum)
        j = int(np.argmax(cand))
        order.append(j)
        used[j] = True
        last = z[j]
    return z[np.asarray(order, dtype=np.int64)]


def _backward_error(coeffs, roots):
    """Relative 2-norm distance between coeffs and lead*prod(x - root), computed in high precision."""
    n = len(roots)
    roots = _leja_order(np.asarray(roots, dtype=np.complex128))
    a_norm = float(np.linalg.norm(coeffs / coeffs[0]))
    # double-precision pass to bound the size of intermediate coefficients
    c = np.zeros(n + 1, dtype=np.complex128)
    c[0] = 1.0
    big = 1.0
    for deg, z in enumerate(roots, start=1):
        c[1:deg + 1] = c[1:deg + 1] - z * c[0:deg]
        big = max(big, float(np.max(np.abs(c[:deg + 1]))))
    if np.isfinite(big):
        prec = 40 + int(np.ceil(np.log10(big * (n + 1) / max(a_norm, 1e-300))))
    else:
        rmax = float(np.max(np.abs(roots)))
        prec = 40 + int(n * np.log10(2.0 + rmax)) + 1
    prec = max(prec, 40)
    with localcontext() as ctx:
        ctx.prec = prec
        zero = Decimal(0)
        cr = np.array([Decimal(1)] + [zero] * n, dtype=object)
        ci = np.array([zero] * (n + 1), dtype=object)
        for deg, z in enumerate(roots, start=1):
            zr = Decimal(float(z.real))
            zi = Decimal(float(z.imag))
            ar = cr[0:deg].copy()
            ai = ci[0:deg].copy()
            if zi == 0:
                cr[1:deg + 1] = cr[1:deg + 1] - ar * zr
                ci[1:deg + 1] = ci[1:deg + 1] - ai * zr
            else:
                cr[1:deg + 1] = cr[1:deg + 1] - (ar * zr - ai * zi)
                ci[1:deg + 1] = ci[1:deg + 1] - (ai * zr + ar * zi)
        lead = Decimal(float(coeffs[0]))
        num = Decimal(0)
        den = Decimal(0)
        for k in range(n + 1):
            a = Decimal(float(coeffs[k]))
            dr = cr[k] * lead - a
            di = ci[k] * lead
            num += dr * dr + di * di
            den += a * a
        if den == 0:
            return float("inf")
        return float((num / den).sqrt())


def _check(problem, solution):
    coeffs = np.asarray(problem, dtype=np.float64).ravel()
    if coeffs.size < 1 or not np.all(np.isfinite(coeffs)):
        return False
    # strip leading zeros (degree is determined by the first non-zero coefficient)
    nz = np.nonzero(coeffs)[0]
    if nz.size == 0:
        return False
    coeffs = coeffs[nz[0]:]
    n = coeffs.size - 1
    z = _complex_list(solution, n)
    if z is None or not np.all(np.isfinite(z)):
        return False
    if n == 0:
        return True
    if np.any(z.real[:-1] < z.real[1:] - SORT_TOL * np.maximum(1.0, np.abs(z[1:]))):
        return False

    w = np.roots(coeffs)
    if w.size == n and _match_ok(z, w):
        return True
    return bool(_backward_error(coeffs, z) <= BACKWARD_TOL)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
