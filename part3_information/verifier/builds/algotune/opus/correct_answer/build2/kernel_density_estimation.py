"""Validator for the kernel_density_estimation task.

The log-density at each query point is recomputed exactly (direct pairwise distances + log-sum-exp) with the
kernel shapes and bandwidth convention of sklearn.neighbors.KernelDensity (the reference):
    log p(q) = logsumexp_j log K(|q - x_j| / h) - log N - log(normalising constant of K_h).
Normalising constants: sklearn's constants are used; for the cosine kernel sklearn's series is wrong for even d
and numerically breaks down (negative/zero -> NaN/+inf output) for most d >= 4, so for that kernel the exact
constant  S_{d-1} h^d \int_0^1 cos(pi r/2) r^(d-1) dr  is accepted as well as sklearn's (when sklearn's is a valid
positive number). One normalisation must be used consistently for all queries.
Per query point the submitted value v is accepted if
  (a) it is accurate: p_lo (1 - RTOL) <= exp(v) <= p_hi (1 + RTOL)   (i.e. ~1e-6 on log p), where p_lo / p_hi bracket
      the exact density by perturbing all distances by a relative 1e-9 (robust to the discontinuity / zero of
      compactly supported kernels at |q - x_j| = h; -inf is accepted where p_lo = 0), or
  (b) it equals the reference output (sklearn KernelDensity, default settings) within 1e-9 relative: sklearn's tree
      code is only accurate to ~1e-15 of the kernel peak, so for very low densities it returns rounding residue
      (e.g. log p = -38 where p = 0); reproducing the reference is accepted, or
  (c) v = -inf where the exact density is below 1e-300 (it underflows when computed in linear space).
Anything else (other values, NaN, +inf, None, wrong length) is rejected; in particular -inf, or an offset value,
is not accepted for a density that is positive and representable.
"""
import math
import numbers

import numpy as np
from scipy.integrate import quad
from scipy.spatial import cKDTree
from scipy.special import gammaln, logsumexp
from sklearn.neighbors import KernelDensity

_RTOL = 1e-6          # relative density error (i.e. ~1e-6 absolute error on log p)
_SK_RTOL = 1e-9       # agreement with sklearn's own output
_UNDERFLOW_LOG = math.log(1e-300)
_DIST_PERT = 1e-9
_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _log_vn(n):
    return 0.5 * n * math.log(math.pi) - gammaln(0.5 * n + 1)


def _log_sn(n):
    return math.log(2 * math.pi) + _log_vn(n - 1)


def _log_norm_factors(d, kernel):
    """Candidate log(integral of the unit-bandwidth kernel over R^d) values (sklearn's, and the exact one)."""
    if kernel == "gaussian":
        return [0.5 * d * math.log(2 * math.pi)]
    if kernel == "tophat":
        return [_log_vn(d)]
    if kernel == "epanechnikov":
        return [_log_vn(d) + math.log(2.0 / (d + 2.0))]
    if kernel == "exponential":
        return [_log_sn(d - 1) + gammaln(d)]
    if kernel == "linear":
        return [_log_vn(d) - math.log(d + 1.0)]
    if kernel == "cosine":
        out = []
        exact = quad(lambda r: r ** (d - 1) * math.cos(0.5 * math.pi * r), 0.0, 1.0, limit=200)[0]
        out.append(math.log(exact) + _log_sn(d - 1))
        factor = 0.0                       # sklearn's series (only valid when positive and finite)
        tmp = 2.0 / math.pi
        for k in range(1, d + 1, 2):
            factor += tmp
            tmp *= -(d - k) * (d - k - 1) * (2.0 / math.pi) ** 2
        if factor > 0 and math.isfinite(factor):
            sk = math.log(factor) + _log_sn(d - 1)
            if math.isfinite(sk) and abs(sk - out[0]) > 1e-12:
                out.append(sk)
        return out
    raise ValueError(kernel)


def _kernel_values(u, kernel):
    """Unnormalised compactly supported kernels k(u), u = dist / h (0 outside the support u >= 1)."""
    inside = u < 1.0
    if kernel == "tophat":
        val = np.ones_like(u)
    elif kernel == "epanechnikov":
        val = 1.0 - u * u
    elif kernel == "linear":
        val = 1.0 - u
    else:  # cosine
        val = np.cos(0.5 * np.pi * np.minimum(u, 1.0))
    return np.where(inside, val, 0.0)


def _log_density_bounds(X, Xq, h, kernel):
    """log of sum_j k(|q - x_j| / h) + log(h^-d / N) (without the kernel-integral constant), plus lower / upper
    bounds obtained by scaling all distances by (1 +- _DIST_PERT). Smooth kernels need no bracketing."""
    N, d = X.shape
    lnorm = -d * math.log(h) - math.log(N)            # kernel-integral constant is subtracted by the caller
    M = Xq.shape[0]
    mid = np.empty(M)
    lo = np.empty(M)
    hi = np.empty(M)
    center = X.mean(axis=0)
    Xc = X - center
    Qc = Xq - center
    xx = np.einsum("ij,ij->i", Xc, Xc)
    qq = np.einsum("ij,ij->i", Qc, Qc)
    if kernel in ("tophat", "epanechnikov", "linear", "cosine") and M > 0:
        # compact support: only pairs closer than h / (1 - _DIST_PERT) contribute; find them with k-d trees
        rmax = h / (1.0 - _DIST_PERT) * (1.0 + 1e-12)
        tq, tx = cKDTree(Qc), cKDTree(Xc)
        if tq.count_neighbors(tx, rmax) <= N * M // 8:
            sdm = tq.sparse_distance_matrix(tx, rmax, output_type="ndarray")
            qi = sdm["i"]
            u = sdm["v"] / h
            with np.errstate(divide="ignore"):
                for arr, fac in ((mid, 1.0), (lo, 1.0 + _DIST_PERT), (hi, 1.0 - _DIST_PERT)):
                    arr[:] = np.log(np.bincount(qi, weights=_kernel_values(u * fac, kernel), minlength=M))
            return mid + lnorm, lo + lnorm, hi + lnorm
    step = max(1, 2_000_000 // max(1, N))
    with np.errstate(divide="ignore", invalid="ignore", over="ignore", under="ignore"):
        for s in range(0, M, step):
            sl = slice(s, s + step)
            d2 = qq[sl, None] + xx[None, :] - 2.0 * (Qc[sl] @ Xc.T)
            np.maximum(d2, 0.0, out=d2)
            # the expansion loses relative accuracy for nearly coincident points: recompute those directly
            ri, ci = np.nonzero(d2 < 1e-6 * (qq[sl, None] + xx[None, :]))
            if ri.size:
                diff = Qc[sl][ri] - Xc[ci]
                d2[ri, ci] = np.einsum("ij,ij->i", diff, diff)
            if kernel == "gaussian":
                mid[sl] = logsumexp(d2 * (-0.5 / (h * h)), axis=1)
                lo[sl] = mid[sl]
                hi[sl] = mid[sl]
                continue
            u = np.sqrt(d2) / h
            if kernel == "exponential":
                mid[sl] = logsumexp(-u, axis=1)
                lo[sl] = mid[sl]
                hi[sl] = mid[sl]
                continue
            mid[sl] = np.log(_kernel_values(u, kernel).sum(axis=1))
            lo[sl] = np.log(_kernel_values(u * (1.0 + _DIST_PERT), kernel).sum(axis=1))
            hi[sl] = np.log(_kernel_values(u * (1.0 - _DIST_PERT), kernel).sum(axis=1))
    return mid + lnorm, lo + lnorm, hi + lnorm


def _as_log_values(x, m):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if a.shape != (m,):
        return None
    if np.any(np.isnan(a)) or np.any(a == np.inf):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Xq = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if kernel not in _KERNELS or not (h > 0) or not math.isfinite(h):
        return False
    if X.ndim != 2 or X.shape[0] == 0:
        return False
    if Xq.ndim != 2:
        if Xq.size == 0:
            Xq = Xq.reshape(0, X.shape[1])
        else:
            return False
    if Xq.shape[1] != X.shape[1]:
        return False
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    M = Xq.shape[0]
    v = _as_log_values(solution["log_density"], M)
    if v is None:
        return False
    if M == 0:
        return True

    core_mid, core_lo, core_hi = _log_density_bounds(X, Xq, h, kernel)
    d = X.shape[1]
    sk = None
    for c in _log_norm_factors(d, kernel):
        ok = _accurate(v, core_lo - c, core_hi - c)
        if np.all(ok):
            return True
        if sk is None:
            try:
                sk = KernelDensity(kernel=kernel, bandwidth=h).fit(X).score_samples(Xq)
            except Exception:
                sk = np.full(M, np.nan)
        with np.errstate(invalid="ignore"):
            same = (v == sk) | (np.isfinite(sk) & (np.abs(v - sk) <= _SK_RTOL * np.maximum(1.0, np.abs(sk))))
        if np.all(ok | same):
            return True
    return False


def _accurate(v, L_lo, L_hi):
    """Per-query test (a) or (c): exact-density agreement, or -inf for an underflowing density."""
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        upper = L_hi + math.log1p(_RTOL)
        lower = L_lo + math.log1p(-_RTOL)
    v_inf = np.isneginf(v)
    ok_inf = v_inf & (np.isneginf(L_lo) | (L_hi < _UNDERFLOW_LOG))
    ok_fin = ~v_inf & (v <= upper) & (v >= lower)
    return ok_inf | ok_fin
