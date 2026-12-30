"""Validator for the kernel_density_estimation task.

Solution: {"log_density": [...]} with one value per query point: log of the KDE
    p(q) = 1/N * sum_i K(||q - x_i|| / h) / (h^d * c_K(d))
for the given kernel and bandwidth (sklearn.neighbors.KernelDensity conventions: compact kernels use
||q - x_i|| < h).

The validator computes this density itself by brute force in log space with the mathematically correct
normalisation constants c_K(d).  For every kernel except one these coincide with sklearn's (the
reference).  The exception is the cosine kernel in even dimension d: there sklearn's normalisation
formula is wrong (it can even be negative, making the reference return NaN, e.g. d = 4).  Therefore a
solution is accepted if it matches EITHER the correctly normalised density OR (where it is finite)
sklearn's KernelDensity.score_samples output, with |s - r| <= 1e-6 + 1e-6*|r| per query point.  Where
the density is exactly zero (compact kernel, no data point within the bandwidth) the solution must be
-inf.  NaN and +inf are always rejected.
"""
import math
import numbers

import numpy as np

RTOL = 1e-6
ATOL = 1e-6
KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _log_unit_ball_volume(d):
    return 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d + 1.0)


def _log_sphere_area(d):          # surface area of the unit sphere in R^d (S_{d-1})
    return math.log(2.0) + 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d)


def _log_norm(kernel, d, h):
    """log of  integral_{R^d} K(||x||/h) dx  (correct values)."""
    if kernel == "gaussian":
        c = 0.5 * d * math.log(2.0 * math.pi)
    elif kernel == "tophat":
        c = _log_unit_ball_volume(d)
    elif kernel == "epanechnikov":
        c = _log_unit_ball_volume(d) + math.log(2.0 / (d + 2.0))
    elif kernel == "exponential":
        c = _log_sphere_area(d) + math.lgamma(d)
    elif kernel == "linear":
        c = _log_unit_ball_volume(d) - math.log(d + 1.0)
    elif kernel == "cosine":
        from scipy.integrate import quad
        val, _ = quad(lambda r: math.cos(0.5 * math.pi * r) * r ** (d - 1), 0.0, 1.0, epsabs=0.0, epsrel=1e-13, limit=200)
        c = _log_sphere_area(d) + math.log(val)
    else:
        raise ValueError(kernel)
    return c + d * math.log(h)


def _log_kernel(kernel, u):
    """log K(u) for scaled distances u >= 0 (array)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        if kernel == "gaussian":
            return -0.5 * u * u
        if kernel == "exponential":
            return -u
        inside = u < 1.0
        out = np.full(u.shape, -np.inf)
        if kernel == "tophat":
            out[inside] = 0.0
        elif kernel == "epanechnikov":
            out[inside] = np.log(1.0 - u[inside] ** 2)
        elif kernel == "linear":
            out[inside] = np.log(1.0 - u[inside])
        elif kernel == "cosine":
            out[inside] = np.log(np.cos(0.5 * np.pi * u[inside]))
        return out


def _true_log_density(X, Xq, kernel, h):
    N, d = X.shape
    xn = np.einsum("ij,ij->i", X, X)
    out = np.empty(Xq.shape[0])
    step = max(1, int(4e6 // max(N, 1)))
    for s in range(0, Xq.shape[0], step):
        Q = Xq[s:s + step]
        qn = np.einsum("ij,ij->i", Q, Q)
        D2 = qn[:, None] + xn[None, :] - 2.0 * (Q @ X.T)
        # refine distances that matter for compact supports near the boundary exactly
        D2 = np.maximum(D2, 0.0)
        if kernel not in ("gaussian", "exponential"):
            near = np.abs(D2 - h * h) <= 1e-9 * (qn[:, None] + xn[None, :] + h * h)
            if np.any(near):
                ii, jj = np.nonzero(near)
                diff = Q[ii] - X[jj]
                D2[ii, jj] = np.einsum("ij,ij->i", diff, diff)
        U = np.sqrt(D2) / h
        LK = _log_kernel(kernel, U)
        m = np.max(LK, axis=1)
        finite = np.isfinite(m)
        res = np.full(Q.shape[0], -np.inf)
        if np.any(finite):
            mf = m[finite]
            res[finite] = mf + np.log(np.sum(np.exp(LK[finite] - mf[:, None]), axis=1))
        out[s:s + step] = res
    return out - math.log(N) - _log_norm(kernel, d, h)


def _sklearn_log_density(X, Xq, kernel, h):
    from sklearn.neighbors import KernelDensity
    kde = KernelDensity(kernel=kernel, bandwidth=float(h))
    kde.fit(X)
    return np.asarray(kde.score_samples(Xq), dtype=np.float64)


def _matches(s, r):
    if np.any(np.isnan(r)) or np.any(np.isposinf(r)):
        return False
    r_ninf = np.isneginf(r)
    if np.any(r_ninf != np.isneginf(s)):
        return False
    fin = ~r_ninf
    return bool(np.all(np.abs(s[fin] - r[fin]) <= ATOL + RTOL * np.abs(r[fin])))


def _check(problem, solution):
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Xq = np.asarray(problem["query_points"], dtype=np.float64)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    if Xq.ndim == 2 and Xq.shape[0] == 0 or (Xq.ndim == 1 and Xq.size == 0):
        ld = solution["log_density"]
        try:
            return len(ld) == 0
        except Exception:
            return False
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
        return False
    if kernel not in KERNELS or not (h > 0) or not np.isfinite(h):
        return False
    s = _real_array(solution["log_density"])
    if s is None or s.shape != (Xq.shape[0],):
        return False
    if np.any(np.isnan(s)) or np.any(np.isposinf(s)):
        return False

    if _matches(s, _true_log_density(X, Xq, kernel, h)):
        return True
    return _matches(s, _sklearn_log_density(X, Xq, kernel, h))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
