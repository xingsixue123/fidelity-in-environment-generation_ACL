"""Validator for polynomial_mixed.

problem = real coefficients, highest degree first.  solution = list of all roots (complex or real numbers), sorted in
descending order by real part and then by imaginary part.  Accepted iff
  * it has exactly `degree` finite entries (numbers, no strings) and is sorted descending by (real, imag) (real parts
    closer than 1e-12 count as equal and then the imaginary parts must be descending),
  * after an optimal one-to-one matching with the reference roots np.roots(coefficients) (what the benchmark uses),
    every root is within  1e-6*|r| + 1e-9 + min(2000 * delta, 1e-3)  of its partner, where
    delta = eps * sum|a_k||r|^k / |p'(r)| is the first-order sensitivity of the root r to a relative coefficient
    perturbation of one rounding error.  The first terms are the "relative error 1e-6" of the task description, the
    last one only widens the tolerance for ill-conditioned roots, where np.roots itself is only accurate to
    ~delta (so a different but equally backward-stable algorithm is not rejected).
"""
import numpy as np

_EPS = np.finfo(float).eps


def _sorted_desc(z):
    if len(z) < 2:
        return True
    re, im = z.real, z.imag
    dre = re[:-1] - re[1:]
    tie = np.abs(dre) <= 1e-12 * np.maximum(1.0, np.maximum(np.abs(re[:-1]), np.abs(re[1:])))
    ok_re = dre > 0
    ok_tie = tie & (im[:-1] >= im[1:])
    return bool(np.all(ok_re | ok_tie))


def _is_solution(problem, solution):
    try:
        a = np.asarray(problem)
        if a.dtype.kind not in "biuf" or a.ndim != 1:
            return False
        a = a.astype(float)
        if not np.all(np.isfinite(a)):
            return False
        nz = np.nonzero(a)[0]
        if len(nz) == 0:
            return False
        a = a[nz[0]:]
        deg = len(a) - 1
        s = np.asarray(solution)
        if s.dtype.kind not in "biufc":
            return False
        s = s.astype(complex).reshape(-1) if s.ndim <= 1 else None
        if s is None or len(s) != deg or not np.all(np.isfinite(s)):
            return False
        if deg == 0:
            return True
        if not _sorted_desc(s):
            return False
        try:
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):
                ref = np.roots(a)
        except ImportError:
            ref = np.roots(a)
        ref = np.asarray(ref, dtype=complex)
        absa = np.abs(a)
        dp = np.polyder(a) if deg >= 1 else np.zeros(1)
        S = np.array([np.polyval(absa, abs(r)) for r in ref])
        with np.errstate(divide="ignore", invalid="ignore"):
            Pp = np.abs(np.array([np.polyval(dp, r) for r in ref]))
            delta = np.where(Pp > 0, _EPS * S / Pp, np.inf)
        tol = 1e-6 * np.abs(ref) + 1e-9 + np.minimum(2000.0 * np.nan_to_num(delta, nan=np.inf, posinf=np.inf), 1e-3)
        # quick path: both sorted descending -> compare elementwise
        order = np.lexsort((ref.imag, ref.real))[::-1]
        r_sorted, tol_sorted = ref[order], tol[order]
        if np.all(np.abs(s - r_sorted) <= tol_sorted):
            return True
        from scipy.optimize import linear_sum_assignment
        C = np.abs(s[:, None] - ref[None, :]) / tol[None, :]
        i, j = linear_sum_assignment(C)
        return bool(np.all(C[i, j] <= 1.0))
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
