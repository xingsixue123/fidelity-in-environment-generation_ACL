"""Validator for kernel_density_estimation.

solution = {'log_density': [one number per query point]}.
The expected values are computed here by an exact brute-force KDE with properly normalised kernels (each kernel
K(|x|/h) is divided by its integral over R^d, so the estimate is a true probability density):
    log f(q) = log( (1/N) sum_i K(|q - x_i| / h) ) - log( integral_{R^d} K(|x|/h) dx ).
NOTE: sklearn's KernelDensity (used by the reference) is NOT used as ground truth for the 'cosine' kernel: its
normalisation constant is wrong for even dimensions (mis-normalised for d=2,6,10 and NaN for d=4,8,12), so the
reference output there is not a valid log-density. For all other kernels / odd d the two agree to ~1e-12.
Accepted iff the answer has one entry per query, no NaN / +inf, and
  * |answer - exact| <= 1e-6 * max(1, |exact|) wherever the exact mean kernel value exp(log f + log_norm) exceeds 1e-12;
  * where it is <= 1e-12 (true density 0 / numerically zero, e.g. compact kernels with no point in range, far-away
    queries) the answer may be -inf or any value whose mean kernel value is <= 1e-10. (The sklearn reference returns
    finite junk such as -42 there because of an internal floor, so a strict "-inf only" rule would reject it.)
"""
import numpy as np


def _log_norm(kernel, d, h):
    from scipy import integrate
    from scipy.special import gammaln

    logS = np.log(2.0) + 0.5 * d * np.log(np.pi) - gammaln(0.5 * d)  # area of the unit sphere S^{d-1}
    logV = 0.5 * d * np.log(np.pi) - gammaln(0.5 * d + 1.0)  # volume of the unit ball
    if kernel == "gaussian":
        v = 0.5 * d * np.log(2 * np.pi)
    elif kernel == "tophat":
        v = logV
    elif kernel == "epanechnikov":
        v = logV + np.log(2.0 / (d + 2.0))
    elif kernel == "exponential":
        v = logS + gammaln(d)
    elif kernel == "linear":
        v = logV - np.log(d + 1.0)
    elif kernel == "cosine":
        a = np.pi / 2.0
        val, _ = integrate.quad(lambda r: r ** (d - 1) * np.cos(a * r), 0.0, 1.0, epsabs=0.0, epsrel=1e-13, limit=500)
        v = logS + np.log(val)
    else:
        raise ValueError("unknown kernel")
    return v + d * np.log(h)


def _exact_log_density(X, Xq, kernel, h):
    from scipy.special import logsumexp

    N, d = X.shape
    mu = X.mean(axis=0)
    Xc = X - mu
    Qc = Xq - mu
    x2 = np.einsum("ij,ij->i", Xc, Xc)
    out = np.empty(Qc.shape[0])
    step = max(1, int(2e7 // N))
    for s in range(0, Qc.shape[0], step):
        q = Qc[s:s + step]
        d2 = np.maximum((q * q).sum(1)[:, None] + x2[None, :] - 2.0 * (q @ Xc.T), 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            if kernel == "gaussian":
                lse = logsumexp(-0.5 * d2 / (h * h), axis=1)
            elif kernel == "exponential":
                lse = logsumexp(-np.sqrt(d2) / h, axis=1)
            elif kernel == "tophat":
                lse = np.log(np.sum(d2 < h * h, axis=1).astype(float))
            elif kernel == "epanechnikov":
                lse = np.log(np.sum(np.maximum(1.0 - d2 / (h * h), 0.0), axis=1))
            elif kernel == "linear":
                lse = np.log(np.sum(np.maximum(1.0 - np.sqrt(d2) / h, 0.0), axis=1))
            elif kernel == "cosine":
                u = np.sqrt(d2) / h
                lse = np.log(np.sum(np.where(u < 1.0, np.cos(0.5 * np.pi * np.minimum(u, 1.0)), 0.0), axis=1))
            else:
                raise ValueError("unknown kernel")
        out[s:s + step] = lse
    return out - np.log(N) - _log_norm(kernel, d, h)


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        Xq = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bw = float(problem["bandwidth"])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1] or X.shape[0] == 0 or not bw > 0:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Xq))):
            return False
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        ld = solution["log_density"]
        if isinstance(ld, (str, bytes, dict)) or ld is None:
            return False
        ld = np.asarray(ld)
        if ld.dtype == object or ld.dtype.kind not in "fiu":
            return False
        ld = ld.astype(float)
        if ld.shape != (Xq.shape[0],):
            return False
        if np.any(np.isnan(ld)) or np.any(ld == np.inf):
            return False
        ref = _exact_log_density(X, Xq, kernel, bw)
        # entries whose true mean kernel value K-bar = exp(log f + log_norm) is <= 1e-12 are "numerically zero"
        # (sklearn itself only resolves K-bar down to ~1e-18..1e-20): accept -inf or anything with K-bar <= 1e-10.
        lognorm = _log_norm(kernel, X.shape[1], bw)
        zero = ref <= np.log(1e-12) - lognorm
        if np.any(ld[zero] > np.log(1e-10) - lognorm):
            return False
        fin = ~zero
        if not np.all(np.isfinite(ref[fin])):
            return False
        if np.any(np.isneginf(ld[fin])):
            return False
        err = np.abs(ld[fin] - ref[fin])
        return bool(np.all(err <= 1e-6 * np.maximum(1.0, np.abs(ref[fin]))))
    except Exception:
        return False
