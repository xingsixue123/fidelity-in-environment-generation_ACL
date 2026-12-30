"""Offline helpers used by build_tests.py to build fair find_zero (P032) tests.

Exact real-root isolation (Sturm sequences over the rationals) for integer polynomials, so that
EVERY real root of a test polynomial can be checked for being reachable in double precision
by the grader's residual criterion |poly(xs, x)| <= 1e-4.  Not used at grading time.
"""
import math
from fractions import Fraction


def stub_poly(xs, x):
    """poly() exactly as in the P032 stub."""
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _trim(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def _deriv(p):
    return [i * c for i, c in enumerate(p)][1:]


def _prem(a, b):
    """remainder of a divided by b (lists of Fractions, low -> high)"""
    a = _trim(a)
    db = len(b) - 1
    while a and len(a) - 1 >= db:
        coef = a[-1] / b[-1]
        shift = len(a) - 1 - db
        for i, bc in enumerate(b):
            a[shift + i] -= coef * bc
        a = _trim(a)
    return a


def _primitive(p):
    """positive rescaling to coprime integer coefficients"""
    den = 1
    for c in p:
        den = den * Fraction(c).denominator // math.gcd(den, Fraction(c).denominator)
    ints = [int(Fraction(c) * den) for c in p]
    g = 0
    for c in ints:
        g = math.gcd(g, abs(c))
    return [c // g for c in ints]


def _sturm(p):
    chain = [_primitive(p), _primitive(_deriv(p))]
    while len(chain[-1]) > 1:
        r = _prem([Fraction(c) for c in chain[-2]], [Fraction(c) for c in chain[-1]])
        if not r:
            break
        chain.append(_primitive([-c for c in r]))
    return chain


def _horner(p, x):
    acc = Fraction(0)
    for c in reversed(p):
        acc = acc * x + c
    return acc


def _variations(chain, x):
    last = 0
    v = 0
    for q in chain:
        s = _horner(q, x)
        s = (s > 0) - (s < 0)
        if s == 0:
            continue
        if last and s != last:
            v += 1
        last = s
    return v


_SPLITS = [Fraction(3, 8), Fraction(5, 13), Fraction(7, 19), Fraction(11, 29), Fraction(13, 37), Fraction(17, 41)]


def real_roots(xs):
    """All real roots of the integer polynomial xs (low->high) as Fractions with relative error
    <= 2**-72, or None if some real root is not simple / the polynomial is constant or zero."""
    p = _trim([int(c) for c in xs])
    if len(p) <= 1:
        return None
    roots = []
    zeros = 0
    while p[0] == 0:
        p = p[1:]
        zeros += 1
    if zeros > 1:
        return None
    if zeros == 1:
        roots.append(Fraction(0))
    if len(p) == 1:
        return roots
    chain = _sturm(p)
    if len(chain[-1]) != 1:
        return None                       # repeated root(s) (possibly complex) -> reject
    bound = 2 + math.ceil(Fraction(max(abs(c) for c in p[:-1]), abs(p[-1])))
    lo, hi = Fraction(-bound), Fraction(bound)
    total = _variations(chain, lo) - _variations(chain, hi)
    stack = [(lo, hi, _variations(chain, lo), _variations(chain, hi))]
    isolated = []
    while stack:
        a, b, va, vb = stack.pop()
        n = va - vb
        if n <= 0:
            continue
        if n == 1:
            isolated.append((a, b))
            continue
        for sp in _SPLITS:
            m = a + (b - a) * sp
            if _horner(p, m) != 0:
                break
        else:
            raise RuntimeError("no split point")
        vm = _variations(chain, m)
        stack.append((a, m, va, vm))
        stack.append((m, b, vm, vb))
    found = 0
    tiny = Fraction(1, 2 ** 72)
    for a, b in isolated:
        sa = _horner(p, a) > 0
        while True:
            if a * b > 0 and (b - a) <= tiny * min(abs(a), abs(b)):
                break
            m = (a + b) / 2
            fm = _horner(p, m)
            if fm == 0:
                a = b = m
                break
            if (fm > 0) == sa:
                a = m
            else:
                b = m
        roots.append((a + b) / 2)
        found += 1
    if found != total:
        raise RuntimeError("root count mismatch")
    return roots


def roots_fair(xs, k_ulps=3, resid=1e-4, noise_cap=3e-5):
    """True if every real root r of xs has a double neighbourhood (+-k_ulps around the double
    nearest to r) where the stub poly() has |value| <= resid, and the floating-point evaluation
    noise at r is small compared with resid."""
    rts = real_roots(xs)
    if not rts:
        return False
    for r in rts:
        rd = float(r)
        s = sum(abs(c) * abs(rd) ** i for i, c in enumerate(xs))
        if 2 * len(xs) * 2.0 ** -53 * s > noise_cap:
            return False
        up = down = rd
        pts = [rd]
        for _ in range(k_ulps):
            up = math.nextafter(up, math.inf)
            down = math.nextafter(down, -math.inf)
            pts += [up, down]
        for x in pts:
            try:
                v = stub_poly(xs, x)
            except OverflowError:
                return False
            if not abs(v) <= resid:
                return False
    return True
