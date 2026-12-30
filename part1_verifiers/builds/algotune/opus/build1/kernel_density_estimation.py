"""Validator for kernel_density_estimation.

A solution is accepted iff it is a dict with "log_density": a list/array of num_query_points real numbers
(-inf allowed for zero density, NaN/+inf not), and for EVERY query point the value agrees with one of the accepted
values for that point:
  (1) the exact log-density  log( 1/N sum_i K_h(x - x_i) )  with the normalised kernel (computed by brute force in
      float64 with log-sum-exp, so it is accurate also far in the tails), or
  (2) the reference value, sklearn KernelDensity(kernel, bandwidth).score_samples (deterministic), or
  (3) cosine kernel only: the exact sum with sklearn's cosine normalisation constant (when that constant is finite).
"Agrees" means: both -inf, or both finite with |value - accepted| <= 1e-6 + 1e-7 * |accepted| (~1e-6 relative
accuracy of the density itself).
Why several accepted values: sklearn's tree-based KDE (the reference) is not accurate for very small densities (it
returns e.g. -41.3 where the exact log-density is -2164, or finite values around -36..-40 where no data point lies
within a compact kernel's support), so exact answers must be accepted; the reference must be accepted too.
sklearn's normalisation is the standard one for gaussian/tophat/epanechnikov/exponential/linear, but its cosine
constant is wrong for d >= 2 (NaN for d = 4, 8, 12, ..., +inf for d = 45, 47, 55), hence (1) uses the correct
constant C_d = S_{d-1} * int_0^1 r^(d-1) cos(pi r/2) dr and (3) keeps the sklearn convention acceptable.
"""
import math
import numbers
import warnings

import numpy as np
from scipy.special import gammaln, logsumexp
from sklearn.neighbors import KernelDensity

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_ATOL = 1e-6
_RTOL = 1e-7
_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")
_LOG_PI = math.log(math.pi)
_LOG_2PI = math.log(2.0 * math.pi)


def _log_vn(n):          # log volume of the unit n-ball
    return 0.5 * n * _LOG_PI - gammaln(0.5 * n + 1.0)


def _log_sn(n):          # log surface area of the unit n-sphere (sklearn's convention)
    return _LOG_2PI + _log_vn(n - 1)


def _log_cosine_norm(d):
    """log( S_{d-1} * int_0^1 r^(d-1) cos(pi r / 2) dr ), the exact normaliser of the cosine kernel (h = 1)."""
    a = 0.5 * math.pi
    integral = 0.0
    term = 1.0                                   # (-1)^m a^(2m) / (2m)!
    for m in range(80):
        integral += term / (d + 2 * m)
        term *= -a * a / ((2 * m + 1) * (2 * m + 2))
    log_sphere = math.log(2.0) + 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d)
    return log_sphere + math.log(integral)


def _log_norm(kernel, d):
    """Exact log of the kernel's integral over R^d (bandwidth 1)."""
    if kernel == "gaussian":
        return 0.5 * d * _LOG_2PI
    if kernel == "tophat":
        return _log_vn(d)
    if kernel == "epanechnikov":
        return _log_vn(d) + math.log(2.0 / (d + 2.0))
    if kernel == "exponential":
        return _log_sn(d - 1) + gammaln(d)
    if kernel == "linear":
        return _log_vn(d) - math.log(d + 1.0)
    return _log_cosine_norm(d)


def _sklearn_cosine_log_norm(d):
    """sklearn's (incorrect for d >= 2) cosine normalisation; None when it is not a finite positive number."""
    factor, tmp = 0.0, 2.0 / math.pi
    for k in range(1, d + 1, 2):
        factor += tmp
        tmp *= -(d - k) * (d - k - 1) * (2.0 / math.pi) ** 2
    if not (factor > 0.0) or not math.isfinite(factor):
        return None
    return math.log(factor) + _log_sn(d - 1)


def _log_kernel_sums(X, Xq, h, kernel):
    """log sum_i K((x - x_i)/h) for every query (unnormalised kernel, K(0) = 1), chunked brute force."""
    n = X.shape[0]
    x2 = np.einsum("ij,ij->i", X, X)
    out = np.empty(Xq.shape[0])
    step = max(1, int(2_000_000 // max(1, n)))
    for a in range(0, Xq.shape[0], step):
        Q = Xq[a:a + step]
        D2 = np.maximum(np.einsum("ij,ij->i", Q, Q)[:, None] + x2[None, :] - 2.0 * (Q @ X.T), 0.0)
        if kernel == "gaussian":
            lk = -0.5 * D2 / (h * h)
        else:
            u = np.sqrt(D2) / h
            inside = u < 1.0
            uc = np.minimum(u, 1.0)
            if kernel == "exponential":
                lk = -u
            elif kernel == "tophat":
                lk = np.where(inside, 0.0, -np.inf)
            elif kernel == "epanechnikov":
                lk = np.where(inside, np.log(np.where(inside, 1.0 - uc * uc, 1.0)), -np.inf)
            elif kernel == "linear":
                lk = np.where(inside, np.log(np.where(inside, 1.0 - uc, 1.0)), -np.inf)
            else:  # cosine
                lk = np.where(inside, np.log(np.where(inside, np.cos(0.5 * math.pi * uc), 1.0)), -np.inf)
        out[a:a + step] = logsumexp(lk, axis=1)
    return out


def _agree(ld, acc):
    """Element-wise agreement of the solution with one candidate vector of accepted values."""
    acc_inf = np.isneginf(acc)
    ok = acc_inf & np.isneginf(ld)
    fin = np.isfinite(acc) & np.isfinite(ld)
    ok |= fin & (np.abs(np.where(fin, ld - acc, 0.0)) <= _ATOL + _RTOL * np.abs(np.where(fin, acc, 0.0)))
    return ok


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Xq = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    bw = float(problem["bandwidth"])
    if kernel not in _KERNELS or not (bw > 0) or not math.isfinite(bw):
        return False
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    nq = Xq.shape[0] if Xq.ndim == 2 else 0

    ld = _as_real_array(solution["log_density"], finite=False)
    if ld is None:
        return False
    if nq == 0:
        return ld.size == 0
    if ld.shape != (nq,) or np.any(np.isnan(ld)) or np.any(ld == np.inf):
        return False
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
        return False
    n, d = X.shape

    ref = np.asarray(KernelDensity(kernel=kernel, bandwidth=bw).fit(X).score_samples(Xq), dtype=np.float64)
    ok = _agree(ld, ref)                                              # (2) reference
    if ok.all():
        return True
    idx = np.flatnonzero(~ok)                                         # only re-check the disagreeing queries
    base = _log_kernel_sums(X, Xq[idx], bw, kernel) - math.log(n) - d * math.log(bw)
    sub = ld[idx]
    ok_sub = _agree(sub, base - _log_norm(kernel, d))                 # (1) exact
    if kernel == "cosine":
        sk_norm = _sklearn_cosine_log_norm(d)
        if sk_norm is not None:
            ok_sub |= _agree(sub, base - sk_norm)                     # (3) exact, sklearn's cosine constant
    return bool(ok_sub.all())
