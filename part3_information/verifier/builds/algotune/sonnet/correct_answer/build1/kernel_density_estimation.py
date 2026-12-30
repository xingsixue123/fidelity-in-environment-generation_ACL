"""Validator for kernel_density_estimation.

solution = {"log_density": [one value per query point]} = log of (1/N) sum_i K_h(q - x_i) with the *normalised*
kernel K_h (integrates to 1 in R^d) for gaussian / tophat / epanechnikov / exponential / linear / cosine.

Reference values
  * gaussian, tophat, epanechnikov, exponential, linear: sklearn.neighbors.KernelDensity(kernel, bandwidth) with
    exact tree traversal (these normalisations are mathematically exact; closed forms agree to 1e-13).
  * cosine: sklearn's cosine normalisation is only correct for odd dimensions (it returns NaN for d = 4, 8, ... and
    a wrong constant for d = 2, 6, 10, ...; for large odd d it loses precision), so the reference is computed
    directly from the definition K(u) = cos(pi |u| / (2 h)) / Z for |u| < h, Z = S_{d-1} h^d int_0^1 r^{d-1} cos(pi r/2) dr.
    For cosine, answers that instead reproduce sklearn's (finite) values are accepted as well.
Compact-support kernels (tophat, epanechnikov, linear, cosine): a query with no data point inside the support has
density exactly 0 (log-density -inf), while sklearn returns a meaningless finite floor (~35 below the peak
log-density).  For those queries both -inf and any value <= peak_log_density - 25 are accepted.  For all other queries
|value - reference| <= 1e-6 * max(1, |reference|).  NaN, +inf, wrong length / type are rejected.  A query whose
nearest data point is within 1e-9 (relative) of the support radius is treated as zero-density (boundary case of
measure zero).
"""
import numpy as np
from scipy.special import gammaln, logsumexp

_RTOL = 1e-6
_COMPACT = ("tophat", "epanechnikov", "linear", "cosine")


def _log_vn(n):
    return 0.5 * n * np.log(np.pi) - gammaln(0.5 * n + 1)


def _log_sphere(d):
    """log of the surface area of the unit sphere in R^d (S_{d-1})."""
    return float(np.log(2.0) + 0.5 * d * np.log(np.pi) - gammaln(0.5 * d))


def _log_cosine_norm(h, d):
    """log Z for the cosine kernel (support radius h)."""
    from scipy.integrate import quad
    val = quad(lambda r: r ** (d - 1) * np.cos(0.5 * np.pi * r), 0.0, 1.0, epsabs=1e-15, epsrel=1e-13, limit=200)[0]
    return _log_sphere(d) + float(np.log(val)) + d * float(np.log(h))


def _log_peak(kernel, h, d):
    """log of the normalised kernel value at distance 0."""
    if kernel == "tophat":
        f = _log_vn(d)
    elif kernel == "epanechnikov":
        f = _log_vn(d) + np.log(2.0 / (d + 2.0))
    elif kernel == "linear":
        f = _log_vn(d) - np.log(d + 1.0)
    elif kernel == "cosine":
        return -_log_cosine_norm(h, d)
    else:
        raise ValueError("no compact support")
    return float(-f - d * np.log(h))


def _match(v, ref, zero, peak):
    ok = np.ones(len(v), dtype=bool)
    if peak is not None:
        floor_ok = (v == -np.inf) | (v <= peak - 25.0)
        ok[zero] = floor_ok[zero]
    live = ~zero
    r = ref[live]
    s = v[live]
    if not np.all(np.isfinite(r)):
        return False
    ok[live] = np.abs(s - r) <= _RTOL * np.maximum(1.0, np.abs(r))
    return bool(np.all(ok))


def _is_solution(problem, solution):
    try:
        import warnings
        from sklearn.neighbors import KernelDensity
        from scipy.spatial.distance import cdist
        X = np.asarray(problem["data_points"], dtype=float)
        Q = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        h = float(problem["bandwidth"])
        if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1] or X.shape[0] == 0 or not h > 0:
            return False
        if kernel not in ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"):
            return False
        N, d = X.shape
        M = Q.shape[0]
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        v = np.asarray(solution["log_density"])
        if v.dtype.kind not in "biuf" or v.shape != (M,):
            return False
        v = v.astype(float)
        if np.any(np.isnan(v)) or np.any(v == np.inf):
            return False
        if M == 0:
            return True
        compact = kernel in _COMPACT
        zero = np.zeros(M, dtype=bool)
        mind = None
        if compact:
            mind = np.empty(M)
            step = max(1, int(4e6 // N))
            for s in range(0, M, step):
                mind[s:s + step] = cdist(Q[s:s + step], X).min(axis=1)
            u = mind / h
            zero = u >= 1.0 - 1e-9
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            sk = KernelDensity(kernel=kernel, bandwidth=h).fit(X).score_samples(Q)
        if kernel != "cosine":
            peak = _log_peak(kernel, h, d) if compact else None
            return _match(v, sk, zero, peak)
        # ---- cosine: exact reference from the definition ----
        logZ = _log_cosine_norm(h, d)
        exact = np.full(M, -np.inf)
        step = max(1, int(4e6 // N))
        for s in range(0, M, step):
            u = cdist(Q[s:s + step], X) / h
            with np.errstate(divide="ignore"):
                lk = np.where(u < 1.0, np.log(np.cos(0.5 * np.pi * np.minimum(u, 1.0))), -np.inf)
            with np.errstate(invalid="ignore"):
                exact[s:s + step] = logsumexp(lk, axis=1) - np.log(N) - logZ
        if _match(v, exact, zero, -logZ):
            return True
        # legacy: values of sklearn's (mis-normalised) cosine kernel, where they are finite
        peak_sk = None
        if np.all(np.isfinite(sk[~zero])):
            return _match(v, sk, zero, -logZ)
        return False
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
