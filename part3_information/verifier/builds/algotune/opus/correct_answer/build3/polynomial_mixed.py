"""Validator for the polynomial_mixed task.

The answer must contain exactly deg(p) roots (complex/real numbers, numpy arrays or
strings like "(1+2j)" accepted), listed in descending order of real part (checked with a
1e-6 slack; the imaginary-part tie-break is not enforced because conjugate pairs have
real parts that differ only by rounding).  The root multiset is accepted if EITHER
  (a) it agrees with the reference np.roots result within relative error 1e-6
      (|z - r| <= 1e-6 * max(|r|, 1e-3), optimal one-to-one matching), as stated in the
      description (np.roots evaluated with single-threaded BLAS as in the task module,
      and with default threading, since for high degrees the result depends on it); OR
  (b) it is backward accurate: rebuilding the polynomial a_n * prod(x - z_i) in extended
      precision (roots multiplied in Leja order) reproduces the given coefficients to
      relative 2-norm error <= 1e-10 (backward-stable methods give ~1e-13).
(b) exists because for degrees >~ 30 these polynomials are so ill-conditioned that
np.roots and other backward-stable eigenvalue methods (e.g. eigenvalues of the
transposed companion matrix) disagree far beyond 1e-6 although both are equally exact
for the given floating-point coefficients; a sloppy answer (one root off by 1e-6
relative, a duplicated or missing root, float32 accuracy) fails both tests.
"""
from contextlib import nullcontext

import numpy as np

try:  # same BLAS threading as the task module's reference solve
    from threadpoolctl import threadpool_limits
except Exception:  # pragma: no cover
    threadpool_limits = None


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def _parse_roots(x):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    if isinstance(x, np.ndarray):
        if x.ndim != 1:
            return None
        if x.dtype.kind in "iufc":
            return np.array(x, dtype=np.complex128)
        if x.dtype.kind not in "OUS":
            return None
        x = x.tolist()
    if not isinstance(x, (list, tuple)):
        return None
    out = []
    for v in x:
        if isinstance(v, (bool, np.bool_)) or v is None:
            return None
        if isinstance(v, bytes):
            v = v.decode()
        if isinstance(v, str):
            v = complex(v.strip().replace(" ", ""))
        elif isinstance(v, (int, float, complex, np.number)):
            v = complex(v)
        else:
            return None
        out.append(v)
    return np.array(out, dtype=np.complex128)


def _leja_order(z):
    """Leja ordering (keeps intermediate products well scaled when expanding)."""
    z = np.asarray(z, dtype=np.complex128)
    n = z.size
    idx = np.empty(n, dtype=np.int64)
    used = np.zeros(n, dtype=bool)
    i = int(np.argmax(np.abs(z)))
    idx[0] = i
    used[i] = True
    with np.errstate(divide="ignore"):
        lp = np.log(np.abs(z - z[i]))
        for k in range(1, n):
            cand = np.where(used, -np.inf, lp)
            i = int(np.argmax(cand))
            if used[i]:
                i = int(np.flatnonzero(~used)[0])
            idx[k] = i
            used[i] = True
            lp = lp + np.log(np.abs(z - z[i]))
    return z[idx]


def _recon_error(roots, c):
    """Relative 2-norm error of c[0] * prod(x - z) vs c (long double, Leja order)."""
    r = np.asarray(_leja_order(roots), dtype=np.clongdouble)
    q = np.zeros(r.size + 1, dtype=np.clongdouble)
    q[0] = 1
    for k, z in enumerate(r):
        q[1:k + 2] = q[1:k + 2] - z * q[0:k + 1]
    q = q * np.longdouble(c[0])
    cl = np.asarray(c, dtype=np.longdouble)
    num = np.sqrt(np.sum(np.abs(q - cl) ** 2))
    den = np.sqrt(np.sum(cl ** 2))
    return float(num / den)


def _check(problem, solution):
    c = np.asarray(problem, dtype=np.float64).ravel()
    if c.size == 0 or not np.all(np.isfinite(c)):
        return False
    nz = np.flatnonzero(c != 0)
    if nz.size == 0:
        return False
    c = c[nz[0]:]
    deg = c.size - 1
    z = _parse_roots(solution)
    if z is None or z.shape != (deg,):
        return False
    if deg == 0:
        return True
    if not np.all(np.isfinite(z)):
        return False
    # descending order of real parts
    re = z.real
    if deg > 1 and np.any(re[1:] > re[:-1] + 1e-6 * np.maximum(1.0, np.abs(re[:-1]))):
        return False

    # (b) backward accuracy (cheap, try first)
    if _recon_error(z, c) <= 1e-10:
        return True
    # (a) agreement with the reference np.roots (computed like the task module, with
    # single-threaded BLAS, and also with the default threading)
    from scipy.optimize import linear_sum_assignment

    refs = []
    try:
        with _single_thread_blas():
            refs.append(np.roots(c))
    except Exception:
        pass
    refs.append(np.roots(c))
    for ref in refs:
        if ref.shape != (deg,) or not np.all(np.isfinite(ref)):
            continue
        D = np.abs(z[:, None] - ref[None, :])
        rows, cols = linear_sum_assignment(D)
        tol = 1e-6 * np.maximum(np.abs(ref[cols]), 1e-3)
        if np.all(D[rows, cols] <= tol):
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
