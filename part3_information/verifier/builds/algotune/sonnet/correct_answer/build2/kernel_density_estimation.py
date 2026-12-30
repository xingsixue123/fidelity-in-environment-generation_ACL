import math
import numpy as np

_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _log_unit_ball_volume(d):
    return 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d + 1.0)


def _log_kernel_integral(kernel, d):
    """log of  integral over R^d of K(|u|) du  for the unnormalised kernels K used by sklearn."""
    logV = _log_unit_ball_volume(d)
    if kernel == "gaussian":
        return 0.5 * d * math.log(2.0 * math.pi)
    if kernel == "tophat":
        return logV
    if kernel == "epanechnikov":
        return logV + math.log(2.0 / (d + 2.0))
    if kernel == "exponential":
        return logV + math.lgamma(d + 1.0)
    if kernel == "linear":
        return logV - math.log(d + 1.0)
    if kernel == "cosine":
        from scipy.integrate import quad
        val, _ = quad(lambda r: r ** (d - 1) * math.cos(0.5 * math.pi * r), 0.0, 1.0, epsabs=0.0, epsrel=1e-13, limit=200)
        return logV + math.log(d) + math.log(val)
    raise ValueError(kernel)


def _log_density(X, Xq, kernel, h):
    from scipy.spatial.distance import cdist
    from scipy.special import logsumexp
    N, d = X.shape
    log_norm = _log_kernel_integral(kernel, d) + d * math.log(h) + math.log(N)
    out = np.empty(Xq.shape[0])
    step = max(1, int(4_000_000 // max(N, 1)))
    for s in range(0, Xq.shape[0], step):
        D = cdist(Xq[s:s + step], X, metric="euclidean")
        u = D / h
        with np.errstate(divide="ignore", invalid="ignore"):
            if kernel == "gaussian":
                lk = logsumexp(-0.5 * u * u, axis=1)
            elif kernel == "exponential":
                lk = logsumexp(-u, axis=1)
            else:
                if kernel == "tophat":
                    K = (u < 1.0).astype(np.float64)
                elif kernel == "epanechnikov":
                    K = np.where(u < 1.0, 1.0 - u * u, 0.0)
                elif kernel == "linear":
                    K = np.where(u < 1.0, 1.0 - u, 0.0)
                else:  # cosine
                    K = np.where(u < 1.0, np.cos(0.5 * math.pi * np.minimum(u, 1.0)), 0.0)
                lk = np.log(K.sum(axis=1))
        out[s:s + step] = lk - log_norm
    return out


_FLOOR = -30.0


def _matches(sol, ref):
    if np.any(np.isnan(ref)) or np.any(ref == np.inf):
        return False
    hi = ref > _FLOOR
    if np.any(np.abs(sol[hi] - ref[hi]) > 1e-6 + 1e-6 * np.abs(ref[hi])):
        return False
    if np.any(sol[~hi] > _FLOOR + 1e-6):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=np.float64)
        Xq = np.asarray(problem["query_points"], dtype=np.float64)
        kernel = problem["kernel"]
        bw = float(problem["bandwidth"])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1] or X.shape[0] == 0:
            return False
        if kernel not in _KERNELS or not (bw > 0) or not np.isfinite(bw):
            return False
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        ld = solution["log_density"]
        if ld is None or isinstance(ld, (str, bytes, dict)):
            return False
        ld = np.asarray(ld)
        if ld.dtype.kind not in "iuf":
            return False
        ld = ld.astype(np.float64)
        m = Xq.shape[0]
        if ld.shape != (m,):
            return False
        # +inf and NaN are never valid; -inf is valid (zero density, compact-support kernels)
        if np.any(np.isnan(ld)) or np.any(ld == np.inf):
            return False
        if m == 0:
            return True
        # Exact normalised kernel density estimate.  Below log-density -30 (density < 1e-13, "numerically
        # zero") the value is not checked precisely: the exact value may be -inf (compact kernels) or hugely
        # negative, and the sklearn reference itself returns arbitrary floors of about -31..-40 there.
        ref = _log_density(X, Xq, kernel, bw)
        if _matches(ld, ref):
            return True
        if kernel == "cosine":
            # sklearn's cosine-kernel normalisation is not the true one for some dimensions (e.g. d = 2, and it
            # yields NaN for d = 4, 6, 8, ...); accept the sklearn reference values too when they are all valid.
            from sklearn.neighbors import KernelDensity
            ref_sk = KernelDensity(kernel=kernel, bandwidth=bw).fit(X).score_samples(Xq)
            if not np.any(np.isnan(ref_sk)) and _matches(ld, ref_sk):
                return True
        return False
    except Exception:
        return False
