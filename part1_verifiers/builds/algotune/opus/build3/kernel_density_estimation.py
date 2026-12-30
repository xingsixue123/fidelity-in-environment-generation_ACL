"""Validator for the kernel_density_estimation task.

The estimator is the one of the reference (sklearn.neighbors.KernelDensity: kernels normalised to integrate to
one in `dims` dimensions, density averaged over the data points). The validator recomputes the density exactly
by brute force in float64 (log-sum-exp, no tree approximation) and accepts {"log_density": L} (length n_query,
finite numbers or -inf; no NaN/+inf) iff for every query, in density space,
    |exp(L_i) - rho_i| <= 1e-7 * rho_i + 1e-13 * rho_peak,
where rho_peak = exp(log kernel norm) is the largest density the estimator can take. The absolute term mirrors
the accuracy of the reference itself: sklearn's tree algorithm is only accurate to ~2e-15 * rho_peak (measured
max e^-34), in BOTH directions, so for queries whose density is below ~1e-13 * rho_peak its log-densities are
noise (e.g. exact -902.3 vs reference -2788.2, exact -158.5 vs reference -89.3; zero densities of compact
kernels come out as ~-37). Such queries are effectively compared as zero (any value <= the floor, incl. -inf).
For compact kernels, data points at distance == bandwidth up to rounding may be counted either way.
Cosine kernel: sklearn's normalisation constant is wrong for dims >= 2 (and NaN for dims = 4, 8, ...); both
sklearn's constant (when finite) and the exact constant are accepted. NaN outputs are always rejected.
"""
import math

import numpy as np

RTOL = 1e-7        # relative accuracy of the density
ATOL_PEAK = 1e-13  # absolute accuracy of the density, relative to the kernel peak density exp(log_norm)
KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _log_vn(n):
    return 0.5 * n * math.log(math.pi) - math.lgamma(0.5 * n + 1)


def _log_sn(n):
    return math.log(2 * math.pi) + _log_vn(n - 1)


def _log_kernel_norm(h, d, kernel):
    if kernel == "gaussian":
        factor = 0.5 * d * math.log(2 * math.pi)
    elif kernel == "tophat":
        factor = _log_vn(d)
    elif kernel == "epanechnikov":
        factor = _log_vn(d) + math.log(2.0 / (d + 2.0))
    elif kernel == "exponential":
        factor = _log_sn(d - 1) + math.lgamma(d)
    elif kernel == "linear":
        factor = _log_vn(d) - math.log(d + 1.0)
    elif kernel == "cosine":
        factor = 0.0
        tmp = 2.0 / math.pi
        for k in range(1, d + 1, 2):
            factor += tmp
            tmp *= -(d - k) * (d - k - 1) * (2.0 / math.pi) ** 2
        factor = math.log(factor) + _log_sn(d - 1)
    else:
        raise ValueError(kernel)
    return -factor - d * math.log(h)


def _log_cosine_norm_exact(h, d):
    """log of the true integral of cos(pi r / (2h)) over the d-ball of radius h."""
    # I_d = int_0^1 r^(d-1) cos(pi r / 2) dr  via the (fast, alternating) Taylor series of cos
    terms = []
    a = 1.0
    for m in range(0, 80):
        terms.append(a / (d + 2 * m))
        a *= -(math.pi / 2) ** 2 / ((2 * m + 1) * (2 * m + 2))
    I = math.fsum(terms)
    log_surface = math.log(2.0) + 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d)
    return -(log_surface + math.log(I)) - d * math.log(h)


def _log_kernel(r2, h, kernel):
    """log K(r) for r^2 = r2 (array), unnormalised (K(0) = 1). Outside the support: -inf."""
    with np.errstate(divide="ignore", invalid="ignore"):
        if kernel == "gaussian":
            return -0.5 * r2 / (h * h)
        r = np.sqrt(r2)
        if kernel == "exponential":
            return -r / h
        inside = r < h
        if kernel == "tophat":
            out = np.zeros_like(r2)
        elif kernel == "epanechnikov":
            out = np.log(np.maximum(1.0 - r2 / (h * h), 0.0))
        elif kernel == "linear":
            out = np.log(np.maximum(1.0 - r / h, 0.0))
        else:  # cosine
            out = np.log(np.maximum(np.cos(0.5 * math.pi * r / h), 0.0))
        out[~inside] = -np.inf
        return out


def _logsumexp_rows(L):
    m = np.max(L, axis=1)
    finite = np.isfinite(m)
    res = np.full(L.shape[0], -np.inf)
    if np.any(finite):
        Lf = L[finite] - m[finite, None]
        res[finite] = m[finite] + np.log(np.sum(np.exp(Lf), axis=1))
    return res


def _reference_interval(X, Q, kernel, h):
    """Return (lower, upper) bounds of log sum_i K(|q - x_i|) (unnormalised kernel, K(0) = 1)."""
    N, d = X.shape
    c = X.mean(axis=0)
    Xc = X - c
    Qc = Q - c
    xn = np.einsum("ij,ij->i", Xc, Xc)
    qn = np.einsum("ij,ij->i", Qc, Qc)
    xmax = float(np.max(xn)) if N else 0.0
    eps = np.finfo(np.float64).eps
    M = Q.shape[0]
    lower = np.empty(M)
    upper = np.empty(M)
    compact = kernel in ("tophat", "epanechnikov", "linear", "cosine")
    if compact:
        # kernel value just inside the boundary (upper bound for ambiguous points)
        delta = 1e-9
        kb = float(_log_kernel(np.array([(h * (1 - delta)) ** 2]), h, kernel)[0])
    B = max(1, int(4_000_000 // max(1, N)))
    for s in range(0, M, B):
        q = Qc[s:s + B]
        r2 = qn[s:s + B, None] + xn[None, :] - 2.0 * (q @ Xc.T)
        np.maximum(r2, 0.0, out=r2)
        if not compact:
            L = _log_kernel(r2, h, kernel)
            val = _logsumexp_rows(L)
            lower[s:s + B] = val
            upper[s:s + B] = val
            continue
        # absolute error bound of r2 (expansion formula) plus a relative margin of 1e-9 on h
        err = 64 * eps * (qn[s:s + B, None] + xmax)
        h2 = h * h
        sure_in = r2 < h2 * (1 - 1e-9) ** 2 - err
        maybe_in = r2 < h2 * (1 + 1e-9) ** 2 + err
        L = _log_kernel(r2, h, kernel)
        Ls = np.where(sure_in, L, -np.inf)
        lo = _logsumexp_rows(Ls)
        amb = np.sum(maybe_in & ~sure_in, axis=1)
        hi = lo.copy()
        has_amb = amb > 0
        if np.any(has_amb):
            extra = np.log(amb[has_amb].astype(np.float64)) + kb
            hi[has_amb] = np.logaddexp(lo[has_amb], extra)
        lower[s:s + B] = lo
        upper[s:s + B] = hi
    return lower, upper


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Q = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if kernel not in KERNELS or not (h > 0) or not math.isfinite(h):
        return False
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    ld = solution["log_density"]
    if ld is None or isinstance(ld, (str, bytes, bytearray, dict, set)):
        return False
    a = np.asarray(ld)
    if a.dtype.kind == "O":
        if any(isinstance(v, (bool, np.bool_, str, bytes)) or v is None for v in a.ravel()):
            return False
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return False
    a = a.astype(np.float64)
    if Q.ndim == 2 and Q.shape[0] == 0:
        return a.size == 0
    if X.ndim != 2 or Q.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Q.shape[1]:
        return False
    M = Q.shape[0]
    if a.shape != (M,):
        return False
    if np.any(np.isnan(a)) or np.any(a == np.inf):
        return False
    lower, upper = _reference_interval(X, Q, kernel, h)
    d = X.shape[1]
    N = X.shape[0]
    norms = []
    try:
        norms.append(_log_kernel_norm(h, d, kernel))   # sklearn's constant (the reference)
    except ValueError:
        pass
    if kernel == "cosine":
        norms.append(_log_cosine_norm_exact(h, d))     # sklearn's cosine constant is wrong for d >= 2
    for c in norms:
        if math.isfinite(c) and _matches(a, lower + (c - math.log(N)), upper + (c - math.log(N)), c):
            return True
    return False


def _matches(a, t_lo, t_hi, c):
    """Density-space acceptance: |rho - rho_true| <= RTOL * rho_true + ATOL_PEAK * exp(c), where exp(c) is the
    largest possible density value (all mass at the query). t_lo/t_hi bound the true log density."""
    floor = c + math.log(ATOL_PEAK)
    log1m = math.log1p(-RTOL)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ub = np.logaddexp(t_hi + math.log1p(RTOL), floor)
        base = t_lo + log1m
        lb = np.where(base > floor, base + np.log1p(-np.exp(np.minimum(floor - base, 0.0))), -np.inf)
    lb = np.where(np.isnan(lb), -np.inf, lb)
    if np.any(a > ub):
        return False
    if np.any(a < lb):
        return False
    return True
