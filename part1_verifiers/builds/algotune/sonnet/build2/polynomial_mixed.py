"""Validator for polynomial_mixed.

solution: list / array of the n complex roots of the real polynomial (descending real part, then descending imaginary part).
Accepted if the roots match, as a multiset (optimal assignment), either
  (A) the reference np.roots result (the benchmark's own definition: relative agreement 1e-6), or
  (C) the true roots of the given coefficients, obtained here by Aberth iteration in 60+ digit decimal arithmetic
      (np.roots itself loses digits on high-degree / clustered-root polynomials, so accurate answers must also pass),
with |z - r| <= 1e-6 * max(1, |r|) for every matched pair.  Order: real parts must be non-increasing (1e-9 slack), and
imaginary parts non-increasing where real parts are exactly equal (as in the reference's sort).
"""
import decimal
from decimal import Decimal

import numpy as np

_TOL = 1e-6


def _complex_vector(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USV":
        raise ValueError
    a = a.astype(complex)
    if a.ndim != 1 or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _match_ok(z, r):
    from scipy.optimize import linear_sum_assignment
    C = np.abs(z[:, None] - r[None, :])
    i, j = linear_sum_assignment(C)
    err = C[i, j] / np.maximum(1.0, np.abs(r[j]))
    return bool(np.all(err <= _TOL))


def _aberth_roots(co, start, max_iter=80):
    """True roots of the real polynomial `co` (descending) via Aberth-Ehrlich in decimal arithmetic."""
    n = len(co) - 1
    prec = 40 + 2 * n
    old = decimal.getcontext().prec
    decimal.getcontext().prec = prec
    try:
        c = [Decimal(float(v)) for v in co]
        lead = c[0]
        c = [v / lead for v in c]
        zr = [Decimal(float(s.real)) for s in start]
        zi = [Decimal(float(s.imag)) for s in start]
        # break exact ties of starting points
        for i in range(n):
            zr[i] += Decimal(i + 1) * Decimal("1e-13")
            zi[i] += Decimal((-1) ** i) * Decimal(i + 1) * Decimal("1e-14")
        eps = Decimal(10) ** (-(prec - 12))
        zero = Decimal(0)
        for _ in range(max_iter):
            maxstep = zero
            nzr = list(zr)
            nzi = list(zi)
            for i in range(n):
                x, y = zr[i], zi[i]
                pr, pi_ = c[0], zero
                dr, di = zero, zero
                for cc in c[1:]:
                    # dp = dp*z + p ; p = p*z + cc
                    ndr = dr * x - di * y + pr
                    ndi = dr * y + di * x + pi_
                    dr, di = ndr, ndi
                    npr = pr * x - pi_ * y + cc
                    npi = pr * y + pi_ * x
                    pr, pi_ = npr, npi
                den = dr * dr + di * di
                if den == 0:
                    continue
                # q = p / dp
                qr = (pr * dr + pi_ * di) / den
                qi = (pi_ * dr - pr * di) / den
                sr, si = zero, zero
                for j in range(n):
                    if j == i:
                        continue
                    ar, ai = x - zr[j], y - zi[j]
                    dd = ar * ar + ai * ai
                    if dd == 0:
                        continue
                    sr += ar / dd
                    si += -ai / dd
                # w = q / (1 - q*s)
                tr = 1 - (qr * sr - qi * si)
                ti = -(qr * si + qi * sr)
                dd = tr * tr + ti * ti
                if dd == 0:
                    continue
                wr = (qr * tr + qi * ti) / dd
                wi = (qi * tr - qr * ti) / dd
                nzr[i] = x - wr
                nzi[i] = y - wi
                step = abs(wr) + abs(wi)
                scale = max(Decimal(1), abs(x) + abs(y))
                if step / scale > maxstep:
                    maxstep = step / scale
            zr, zi = nzr, nzi
            if maxstep < eps:
                break
        return np.array([complex(float(a), float(b)) for a, b in zip(zr, zi)])
    finally:
        decimal.getcontext().prec = old


def _check(problem, solution):
    co = np.trim_zeros(np.asarray(problem, dtype=float).reshape(-1), "f")
    if co.size < 2 or not np.all(np.isfinite(co)):
        return False
    n = co.size - 1
    z = _complex_vector(solution)
    if z.shape != (n,):
        return False

    # ordering: real parts non-increasing; imag non-increasing where real parts are exactly equal
    re, im = z.real, z.imag
    if n > 1:
        if np.any(re[1:] > re[:-1] + 1e-9 * np.maximum(1.0, np.abs(re[:-1]))):
            return False
        eq = re[1:] == re[:-1]
        if np.any(im[1:][eq] > im[:-1][eq]):
            return False

    ref = np.roots(co)
    if _match_ok(z, ref):
        return True
    truth = _aberth_roots(co, ref)
    return _match_ok(z, truth)


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):
                return bool(_check(problem, solution))
        except ImportError:
            return bool(_check(problem, solution))
    except Exception:
        return False
