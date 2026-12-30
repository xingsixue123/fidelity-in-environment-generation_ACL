"""Validator for the kernel_density_estimation task.

`log_density` must hold one value per query point equal to log f(q), f(q) = c / N * S(q),
S(q) = sum_i K(||q - x_i|| / h), with scikit-learn's kernel shapes and normalisation c (the reference is
sklearn.neighbors.KernelDensity with exact evaluation).  S is computed here exactly by brute force.  To be robust to
floating point at the support boundary of the compact kernels every distance may move by a relative 1e-10, which
gives an interval [S_lo, S_hi].

A value v is accepted when S_v = exp(v) N / c satisfies
        S_lo (1 - 1e-7) - A <= S_v <= S_hi (1 + 1e-7) + A,     A = 1e-12 * N
(i.e. relative accuracy 1e-7 on the density, plus an absolute floor of 1e-12 kernel-units per data point).
The floor is needed because the reference itself (sklearn's tree algorithm, even with rtol = atol = 0) is only
accurate to ~1e-15 * N kernel units: where the true sum is tiny or zero (far queries, or no point inside a compact
support) it returns round-off residue instead of the exact value / -inf.  Both the exact value (incl. -inf) and the
residue are therefore accepted; NaN and +inf are rejected.
Cosine kernel: sklearn's normalisation constant is mathematically wrong for most dimensions (and negative ->
NaN output for some).  Values normalised either with sklearn's constant or with the exact constant
c = 1 / (h^d S_{d-1} int_0^1 cos(pi u / 2) u^(d-1) du) are accepted; when sklearn's constant is not finite the
reference output itself (NaN / inf pattern) is accepted too.
"""
import math

import numpy as np
from scipy.integrate import quad
from scipy.spatial.distance import cdist
from scipy.special import gammaln, logsumexp

KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")
DIST_RTOL = 1e-10
S_RTOL = 1e-7
S_ATOL_PER_POINT = 1e-12


def _log_vn(d):
    return 0.5 * d * math.log(math.pi) - gammaln(0.5 * d + 1.0)


def _log_sn(d):
    return math.log(2.0 * math.pi) + _log_vn(d - 1)


def _c_log(x):
    """log with C semantics: log(0) = -inf, log(negative) = nan."""
    if x > 0:
        return math.log(x)
    if x == 0:
        return -math.inf
    return math.nan


def _log_kernel_norm_sklearn(h, d, kernel):
    """Exactly scikit-learn's _log_kernel_norm (sklearn/neighbors/_binary_tree.pxi.tp)."""
    if kernel == "gaussian":
        factor = 0.5 * d * math.log(2.0 * math.pi)
    elif kernel == "tophat":
        factor = _log_vn(d)
    elif kernel == "epanechnikov":
        factor = _log_vn(d) + math.log(2.0 / (d + 2.0))
    elif kernel == "exponential":
        factor = _log_sn(d - 1) + gammaln(d)
    elif kernel == "linear":
        factor = _log_vn(d) - math.log(d + 1.0)
    elif kernel == "cosine":
        factor = 0.0
        tmp = 2.0 / math.pi
        for k in range(1, d + 1, 2):
            factor += tmp
            tmp *= -(d - k) * (d - k - 1) * (2.0 / math.pi) ** 2
        factor = _c_log(factor) + _log_sn(d - 1)
    else:
        raise ValueError(kernel)
    return -factor - d * math.log(h)


def _log_cosine_norm_exact(h, d):
    integral = quad(lambda u: math.cos(0.5 * math.pi * u) * u ** (d - 1), 0.0, 1.0,
                    epsabs=0.0, epsrel=1e-13, limit=200)[0]
    return -(math.log(integral) + _log_sn(d - 1)) - d * math.log(h)


def _log_kernel(u, kernel):
    """Elementwise log K(u) for scaled distance u = dist / h; -inf outside the support."""
    with np.errstate(divide="ignore", invalid="ignore"):
        if kernel == "gaussian":
            return -0.5 * u * u
        if kernel == "exponential":
            return -u
        inside = u < 1.0
        if kernel == "tophat":
            return np.where(inside, 0.0, -np.inf)
        if kernel == "epanechnikov":
            return np.where(inside, np.log(np.maximum(1.0 - u * u, 0.0)), -np.inf)
        if kernel == "linear":
            return np.where(inside, np.log(np.maximum(1.0 - u, 0.0)), -np.inf)
        if kernel == "cosine":
            return np.where(inside, np.log(np.maximum(np.cos(0.5 * np.pi * u), 0.0)), -np.inf)
    raise ValueError(kernel)


def _log_sum_bounds(X, Q, h, kernel):
    """Per query: (log S_lo, log S_mid, log S_hi) of the unnormalised kernel sum (chunked brute force)."""
    N = X.shape[0]
    M = Q.shape[0]
    lo = np.empty(M)
    mid = np.empty(M)
    hi = np.empty(M)
    chunk = max(1, int(2_000_000 // max(N, 1)))
    for s in range(0, M, chunk):
        dist = cdist(Q[s:s + chunk], X)
        u = dist / h
        mid[s:s + chunk] = logsumexp(_log_kernel(u, kernel), axis=1)
        lo[s:s + chunk] = logsumexp(_log_kernel(u * (1.0 + DIST_RTOL) + 1e-12, kernel), axis=1)
        hi[s:s + chunk] = logsumexp(_log_kernel(np.maximum(u * (1.0 - DIST_RTOL) - 1e-12, 0.0), kernel), axis=1)
    return lo, mid, hi


def _parse(vals, M):
    if vals is None or isinstance(vals, (str, bytes, dict, set)):
        return None
    if isinstance(vals, np.ndarray) and vals.dtype == object and vals.ndim == 1:
        vals = vals.tolist()
    if isinstance(vals, np.ndarray):
        if vals.ndim != 1 or vals.dtype.kind not in "iuf":
            return None
        arr = vals.astype(np.float64)
    else:
        if not isinstance(vals, (list, tuple)):
            return None
        vals = list(vals)
        arr = np.empty(len(vals))
        for i, v in enumerate(vals):
            if v is None or isinstance(v, (bool, np.bool_, str, bytes, complex, np.complexfloating,
                                           list, tuple, dict, set, np.ndarray)):
                return None
            arr[i] = float(v)
    if arr.shape != (M,):
        return None
    return arr


def _accept(v, lo, hi, log_c, N):
    """v: submitted log densities; lo/hi: log S bounds; log_c: finite log normalisation (incl. -log N).

    Comparison of kernel sums on a linear scale (S <= N, no overflow): relative tolerance S_RTOL plus the absolute
    slack A = S_ATOL_PER_POINT * N (precision floor of the reference implementation)."""
    if np.any(np.isnan(v)) or np.any(v == np.inf):
        return False
    with np.errstate(over="ignore", under="ignore"):
        Sv = np.exp(np.minimum(v - log_c, 800.0))
        Slo = np.exp(lo)
        Shi = np.exp(hi)
    A = S_ATOL_PER_POINT * N
    return bool(np.all((Sv >= Slo * (1.0 - S_RTOL) - A) & (Sv <= Shi * (1.0 + S_RTOL) + A)))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Q = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    if X.ndim != 2 or Q.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Q.shape[1]:
        return False
    if kernel not in KERNELS or not (h > 0) or not math.isfinite(h):
        return False
    M = Q.shape[0]
    vals = solution["log_density"]
    if M == 0:
        try:
            return len(vals) == 0
        except Exception:
            return False
    v = _parse(vals, M)
    if v is None:
        return False
    N, d = X.shape
    lo, mid, hi = _log_sum_bounds(X, Q, h, kernel)

    candidates = []
    lc_sk = _log_kernel_norm_sklearn(h, d, kernel)
    if math.isfinite(lc_sk):
        candidates.append(lc_sk - math.log(N))
    if kernel == "cosine":
        try:
            candidates.append(_log_cosine_norm_exact(h, d) - math.log(N))
        except Exception:
            pass
    for log_c in candidates:
        if _accept(v, lo, hi, log_c, N):
            return True
    if not math.isfinite(lc_sk):
        # degenerate sklearn normalisation: accept the reference's own NaN / inf pattern
        expected = (lc_sk - math.log(N)) + mid
        return bool(np.array_equal(v, expected, equal_nan=True)) and not np.any(np.isfinite(expected))
    return False
