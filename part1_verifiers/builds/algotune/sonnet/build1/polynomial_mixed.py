"""Validator for polynomial_mixed: all roots of the real polynomial (descending coefficients), returned sorted in
descending order by real part (ties: by imaginary part).

A list of roots is accepted when
  * it has exactly `degree` finite entries (complex numbers; real numbers / strings like '1+2j' are fine),
  * it is sorted descending by (real, imag) (exact lexicographic order, or up to a 1e-9 tie tolerance),
  * and it is correct, i.e. EITHER (a) it agrees with the reference np.roots result within 1e-6 (relative, with
    an absolute floor of 1e-6 for roots of modulus < 1), matched one-to-one,
    OR (b) the roots reproduce the polynomial: the coefficients of prod(x - r_i) differ from the given ones by
    less than 1e-8 in relative 2-norm (Vieta test, permutation invariant).
(b) is needed because for high degrees the reference np.roots is itself inaccurate (ill-conditioned problem), so
more accurate roots must not be rejected; (a) is needed because the reference result itself must be accepted."""
import numpy as np


def _complex_vector(x):
    a = np.asarray(x)
    if a.dtype.kind in 'fiuc':
        a = a.astype(np.complex128)
    elif a.dtype.kind in 'US' or a.dtype == object:
        flat = []
        for v in a.reshape(-1).tolist():
            if isinstance(v, (bytes, bytearray)):
                v = v.decode()
            if isinstance(v, str):
                v = complex(v.replace(' ', '').replace('i', 'j').replace('I', 'j'))
            elif isinstance(v, (bool, np.bool_)) or v is None:
                raise ValueError('bad entry')
            else:
                v = complex(v)
            flat.append(v)
        a = np.array(flat, dtype=np.complex128).reshape(a.shape)
    else:
        raise ValueError('bad dtype')
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def _sorted_ok(z):
    tol = 1e-9
    re, im = z.real, z.imag
    r0, r1 = re[:-1], re[1:]
    i0, i1 = im[:-1], im[1:]
    exact = (r0 > r1) | ((r0 == r1) & (i0 >= i1))
    scale = np.maximum(1.0, np.abs(r0))
    approx = (r0 > r1 + tol * scale) | ((np.abs(r0 - r1) <= tol * scale) & (i0 >= i1 - tol * np.maximum(1.0, np.abs(i0))))
    return bool(np.all(exact | approx))


def is_solution(problem, solution):
    try:
        a = np.asarray(problem, dtype=np.float64).reshape(-1)
        if not np.all(np.isfinite(a)):
            return False
        a = np.trim_zeros(a, 'f')
        deg = len(a) - 1
        if deg < 1:
            return False
        z = _complex_vector(solution)
        if z.ndim != 1 or z.shape[0] != deg:
            return False
        if deg > 1 and not _sorted_ok(z):
            return False
        # (a) agreement with the reference
        import warnings
        from contextlib import nullcontext
        try:   # the reference computes np.roots with single-threaded BLAS (results of large problems depend on it)
            from threadpoolctl import threadpool_limits
            ctx = threadpool_limits(limits=1)
        except Exception:
            ctx = nullcontext()
        with warnings.catch_warnings(), ctx:
            warnings.simplefilter('ignore')
            ref = np.roots(a)
        ref = np.array(sorted(ref, key=lambda w: (w.real, w.imag), reverse=True), dtype=np.complex128)
        tol = 1e-6 * np.maximum(1.0, np.abs(ref))
        if np.all(np.abs(z - ref) <= tol):
            return True
        from scipy.optimize import linear_sum_assignment
        C = np.abs(z[:, None] - ref[None, :])
        r, c = linear_sum_assignment(C)
        if np.all(C[r, c] <= tol[c]):
            return True
        # (b) the roots reproduce the polynomial (Vieta). np.poly accumulates round-off that depends on the order of
        # the factors (sorted roots are the worst case), so the best of a few fixed orders is used.
        na = np.linalg.norm(a)
        rng = np.random.RandomState(12345)
        best = np.inf
        for trial in range(4):
            zz = z if trial == 0 else z[rng.permutation(deg)]
            b = np.poly(zz) * a[0]
            best = min(best, float(np.linalg.norm(b - a) / na))
            if best <= 1e-8:
                return True
        return False
    except Exception:
        return False
