"""Validator for polynomial_mixed (all roots of a real polynomial, listed in descending order).

problem = coefficient list in descending powers (leading zeros are stripped). solution = list of `degree` numbers
(real or complex; complex given as Python complex / numpy complex). Accepted iff

  * exactly `degree` finite numbers, sorted descending by real part (ties, |dRe| <= 1e-9, broken by descending
    imaginary part, same tolerance);
  * AND the multiset of roots is correct, in either of two senses:
    (A) forward (checked for degree <= 60): after an optimal one-to-one matching with the true roots (np.roots polished by Aberth iterations in
        extended precision), every root is within 1e-6 * max(|root|, 1e-2) of its partner;
    (B) backward: the polynomial a0 * prod(x - z_i) rebuilt from the answer in EXACT arithmetic reproduces the input
        coefficients, max_k |c_k - a_k| <= 1e-11 * max_k |a_k|. This accepts any backward-stable answer, which is
        what any double-precision solver (including the reference np.roots) can deliver on ill-conditioned inputs
        (np.roots is wrong by >1e-6 in the forward sense from degree ~25 on for this generator), and rejects
        float32-quality / rounded / duplicated roots (backward error >= 1e-8).
"""
import numpy as np


def _strip(coeffs):
    nz = np.nonzero(coeffs)[0]
    if len(nz) == 0:
        raise ValueError("zero polynomial")
    return coeffs[nz[0]:]


def _horner(c, z):
    p = np.zeros_like(z) + c[0]
    dp = np.zeros_like(z)
    for ck in c[1:]:
        dp = dp * z + p
        p = p * z + ck
    return p, dp


def _truth_roots(a):
    """np.roots polished with Aberth-Ehrlich iterations in extended precision. Returns (roots, converged)."""
    z0 = np.roots(a)
    n = len(z0)
    c = a.astype(np.longdouble)
    z = z0.astype(np.clongdouble)
    ok = False
    for _ in range(80):
        p, dp = _horner(c, z)
        with np.errstate(all="ignore"):
            diff = z[:, None] - z[None, :]
            np.fill_diagonal(diff, 1)
            s = (1 / diff).sum(axis=1) - 1
            ratio = p / dp
            w = ratio / (1 - ratio * s)
        if not np.all(np.isfinite(w)):
            break
        z = z - w
        if np.max(np.abs(w)) <= 1e-17 * max(1.0, float(np.max(np.abs(z)))):
            ok = True
            break
    if not np.all(np.isfinite(z)):
        return z0, False
    return z.astype(complex), ok


def _pow2_parts(x):
    num, den = float(x).as_integer_ratio()  # x = num / den, den is a power of two
    return num, den.bit_length() - 1


def _backward_error(a, roots):
    """max_k |a0*prod(x - z_i) coefficient_k - a_k| / max|a|, computed exactly."""
    from fractions import Fraction

    n = len(roots)
    parts = []
    E = 0
    for z in roots:
        zr, zi = complex(z).real, complex(z).imag
        mr, kr = _pow2_parts(zr)
        mi, ki = _pow2_parts(zi)
        parts.append((mr, kr, mi, ki))
        E = max(E, kr, ki)
    big = 1 << E
    cr = np.array([1] + [0] * n, dtype=object)
    ci = np.array([0] * (n + 1), dtype=object)
    for (mr, kr, mi, ki) in parts:
        A = mr << (E - kr)
        B = mi << (E - ki)
        ncr = cr * big
        nci = ci * big
        ncr[1:] = ncr[1:] - (A * cr[:-1] - B * ci[:-1])
        nci[1:] = nci[1:] - (A * ci[:-1] + B * cr[:-1])
        cr, ci = ncr, nci
    den = Fraction(1, 1 << (E * n))
    a0 = Fraction(float(a[0]))
    worst = 0.0
    for k in range(n + 1):
        dr = float(Fraction(int(cr[k])) * den * a0 - Fraction(float(a[k])))
        di = float(Fraction(int(ci[k])) * den * a0)
        worst = max(worst, float(np.hypot(dr, di)))
    return worst / float(np.max(np.abs(a)))


def is_solution(problem, solution):
    try:
        from scipy.optimize import linear_sum_assignment

        a = _strip(np.asarray(problem, dtype=float).ravel())
        if not np.all(np.isfinite(a)):
            return False
        n = len(a) - 1
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        z = np.asarray(solution)
        if z.dtype == object or z.dtype.kind not in "fiuc":
            return False
        z = z.astype(complex)
        if n == 0:
            return z.size == 0
        if z.shape != (n,) or not np.all(np.isfinite(z)):
            return False
        # ordering: descending by real part, then descending by imaginary part
        ts = 1e-9
        re, im = z.real, z.imag
        dre = re[:-1] - re[1:]
        if np.any(dre < -ts):
            return False
        tie = np.abs(dre) <= ts
        if np.any(tie & (im[:-1] - im[1:] < -ts)):
            return False

        # (A) forward accuracy against polished true roots
        t, conv = None, False
        if n <= 60:  # for higher degrees every double-precision solver is only backward-stable: use (B)
            try:
                t, conv = _truth_roots(a)
            except Exception:
                t, conv = None, False
        if conv:
            D = np.abs(z[:, None] - t[None, :])
            ri, ci = linear_sum_assignment(D)
            tol = 1e-6 * np.maximum(np.abs(t[ci]), 1e-2)
            if np.all(D[ri, ci] <= tol):
                return True
        # (B) backward error in exact arithmetic
        return bool(_backward_error(a, z) <= 1e-11)
    except Exception:
        return False
