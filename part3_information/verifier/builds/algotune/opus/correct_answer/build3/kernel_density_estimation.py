"""Validator for the kernel_density_estimation task.

Each submitted log-density value is accepted if it matches EITHER
  (a) the exact value: brute force over all data points in float64 with
      scikit-learn's kernel conventions (gaussian, tophat, epanechnikov, exponential,
      linear, cosine; density averaged over the N points), bracketed by evaluating with
      distances inflated / deflated by a relative 1e-9 (robust to rounding at the
      discontinuous tophat edge and at compact-support boundaries); or
  (b) the reference implementation's value (sklearn KernelDensity(kernel, bandwidth)
      .fit(X).score_samples(Xq), recomputed here),
with tolerance |diff| <= 1e-6 * (1 + |value|) on the log scale; -inf must match -inf.
(if neither matches and all mismatching queries lie in the far tail, where the density
is < 1e-6 of the kernel peak, the other standard sklearn tree configurations --
ball_tree and/or depth-first traversal -- are also tried).
(b) is needed because the reference is not exact in the far tails: sklearn's tree KDE
(atol = rtol = 0) keeps log-domain bounds whose rounding leaves absolute errors up to
~1e-9 of the kernel peak (e.g. -86.7 instead of the exact -256.9, or a finite value
where the density is exactly 0).  Both the reference and exact answers are therefore
accepted, but not arbitrary values in the tails.

Cosine kernel: sklearn's normalisation constant is wrong for this kernel (its series is
invalid for even dimension, giving NaN or wrong values, and loses precision for large
d).  For (a) both the mathematically correct constant (integral computed numerically)
and sklearn's constant (when finite) are accepted; an all-NaN answer is accepted exactly
when the reference itself returns NaN there.  NaN and +inf are otherwise rejected.
"""
from math import lgamma, log, pi

import numpy as np

_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _log_kernel_norm(h, d, kernel):
    LOG_PI = log(pi)
    LOG_2PI = log(2 * pi)

    def logVn(n):
        return 0.5 * n * LOG_PI - lgamma(0.5 * n + 1)

    def logSn(n):
        return LOG_2PI + logVn(n - 1)

    if kernel == "gaussian":
        factor = 0.5 * d * LOG_2PI
    elif kernel == "tophat":
        factor = logVn(d)
    elif kernel == "epanechnikov":
        factor = logVn(d) + log(2.0 / (d + 2.0))
    elif kernel == "exponential":
        factor = logSn(d - 1) + lgamma(d)
    elif kernel == "linear":
        factor = logVn(d) - log(d + 1.0)
    elif kernel == "cosine":
        factor = 0.0
        tmp = 2.0 / pi
        for k in range(1, d + 1, 2):
            factor += tmp
            tmp *= -(d - k) * (d - k - 1) * (2.0 / pi) ** 2
        factor = log(factor) + logSn(d - 1)
    else:
        raise ValueError("unknown kernel")
    return -factor - d * log(h)


def _log_cosine_norm_true(h, d):
    """Correct log normalisation of the cosine kernel cos(pi r / 2h) 1{r<h} in R^d."""
    from scipy.integrate import quad

    I, _ = quad(lambda r: np.cos(0.5 * np.pi * r) * r ** (d - 1), 0.0, 1.0,
                epsabs=0.0, epsrel=1e-13, limit=200)
    LOG_PI = log(pi)
    logV = 0.5 * (d - 2) * LOG_PI - lgamma(0.5 * (d - 2) + 1)  # V_{d-2}
    logS = log(2 * pi) + logV  # surface area of the unit sphere in R^d
    return -(log(I) + logS) - d * log(h)


def _logsumexp_rows(L):
    m = np.max(L, axis=1)
    out = np.full(L.shape[0], -np.inf)
    fin = np.isfinite(m)
    if np.any(fin):
        Lf = L[fin]
        mf = m[fin]
        out[fin] = mf + np.log(np.sum(np.exp(Lf - mf[:, None]), axis=1))
    return out


def _log_sum_kernel(d2, h, kernel):
    """log sum_j K(d_j) for each row, with d2 the squared distances (row per query)."""
    if kernel == "gaussian":
        return _logsumexp_rows(-0.5 * d2 / (h * h))
    d = np.sqrt(d2)
    if kernel == "exponential":
        return _logsumexp_rows(-d / h)
    inside = d < h
    with np.errstate(divide="ignore", invalid="ignore"):
        if kernel == "tophat":
            s = np.sum(inside, axis=1).astype(np.float64)
        elif kernel == "epanechnikov":
            s = np.sum(np.where(inside, 1.0 - d2 / (h * h), 0.0), axis=1)
        elif kernel == "linear":
            s = np.sum(np.where(inside, 1.0 - d / h, 0.0), axis=1)
        elif kernel == "cosine":
            s = np.sum(np.where(inside, np.cos(0.5 * np.pi * d / h), 0.0), axis=1)
        else:
            raise ValueError("unknown kernel")
        return np.log(s)


def _bounds(X, Q, h, kernel):
    """Return (log_lo, log_hi) bracketing the exact log-density at each query."""
    N, dim = X.shape
    M = Q.shape[0]
    mu = X.mean(axis=0)
    Xc = X - mu
    Qc = Q - mu
    x2 = np.einsum("ij,ij->i", Xc, Xc)
    lo = np.empty(M)
    hi = np.empty(M)
    delta = 1e-9
    block = max(1, int(1_000_000 // max(N, 1)))
    for s in range(0, M, block):
        q = Qc[s:s + block]
        q2 = np.einsum("ij,ij->i", q, q)
        D2 = q2[:, None] + x2[None, :] - 2.0 * (q @ Xc.T)
        eabs = 1e-12 * (q2[:, None] + x2[None, :])
        d2_small = np.maximum(D2 - eabs, 0.0) * (1.0 - delta) ** 2
        d2_large = np.maximum(D2 + eabs, 0.0) * (1.0 + delta) ** 2
        lo[s:s + block] = _log_sum_kernel(d2_large, h, kernel)
        hi[s:s + block] = _log_sum_kernel(d2_small, h, kernel)
    return lo, hi


def _sklearn_kde(X, Q, kernel, h, algorithm, breadth_first):
    try:
        from sklearn.neighbors import KernelDensity

        with np.errstate(all="ignore"):
            kde = KernelDensity(kernel=kernel, bandwidth=h, algorithm=algorithm,
                                breadth_first=breadth_first)
            v = kde.fit(X).score_samples(Q)
        return np.asarray(v, dtype=np.float64)
    except Exception:
        return None


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Q = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if kernel not in _KERNELS or not (h > 0) or not np.isfinite(h):
        return False
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    raw = solution["log_density"]
    if raw is None or isinstance(raw, (str, bytes, dict, set)):
        return False
    a0 = np.asarray(raw)
    if Q.size == 0 or (Q.ndim == 2 and Q.shape[0] == 0):
        return a0.size == 0
    if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1] or X.shape[0] == 0:
        return False
    M = Q.shape[0]
    if a0.dtype.kind not in "iuf" or a0.shape != (M,):
        return False
    sol = np.array(a0, dtype=np.float64)
    if np.any(sol == np.inf):
        return False
    dim = X.shape[1]
    N = X.shape[0]

    # (b) the reference implementation's values (default sklearn configuration)
    sk = _sklearn_kde(X, Q, kernel, h, "auto", True)
    if sk is not None and sk.shape != (M,):
        sk = None

    sol_nan = np.isnan(sol)
    if np.any(sol_nan):
        # NaN only acceptable where the reference itself is NaN (cosine-kernel bug)
        if sk is None or not np.all(np.isnan(sk[sol_nan])):
            return False

    # (a) exact values, bracketed
    log_lo, log_hi = _bounds(X, Q, h, kernel)  # log sum_j K(d_ij), no constants
    norms = []
    if kernel == "cosine":
        norms.append(_log_cosine_norm_true(h, dim))
        try:
            lk_sk = _log_kernel_norm(h, dim, kernel)
            if np.isfinite(lk_sk):
                norms.append(lk_sk)
        except ValueError:
            pass
    else:
        norms.append(_log_kernel_norm(h, dim, kernel))

    ok_any = sol_nan.copy()  # NaN entries were checked against the reference above
    with np.errstate(invalid="ignore", over="ignore"):
        if sk is not None:
            tol_sk = 1e-6 * (1.0 + np.abs(sk))
            ok_any |= (sol == sk) | (np.abs(sol - sk) <= tol_sk)
        for lk in norms:
            lo = log_lo + lk - log(N)
            hi = log_hi + lk - log(N)
            zero = hi == -np.inf  # exact density is 0 -> must be -inf
            mag = np.where(np.isfinite(hi), np.abs(hi), 0.0)
            tol = 1e-6 * (1.0 + mag)
            ok = np.where(zero, sol == -np.inf,
                          (sol <= hi + tol) & ((lo == -np.inf) | (sol >= lo - tol)))
            ok_any |= ok & ~sol_nan
    if np.all(ok_any):
        return True
    # Lazily also accept the other standard sklearn tree configurations, whose
    # far-tail rounding garbage differs from the default one.  They can only differ
    # from the exact value where the density is tiny relative to the kernel peak, so
    # skip them (reject at once) if any failing query is outside that tail region.
    with np.errstate(over="ignore", under="ignore"):
        u_hi = np.exp(log_hi - log(N))  # density / kernel-peak normalisation, <= 1
    if np.any(~ok_any & (u_hi >= 1e-6)):
        return False
    for alg, bf in (("ball_tree", True), ("kd_tree", False), ("ball_tree", False)):
        v = _sklearn_kde(X, Q, kernel, h, alg, bf)
        if v is None or v.shape != (M,):
            continue
        with np.errstate(invalid="ignore", over="ignore"):
            ok_any |= (sol == v) | (np.abs(sol - v) <= 1e-6 * (1.0 + np.abs(v)))
        if np.all(ok_any):
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
