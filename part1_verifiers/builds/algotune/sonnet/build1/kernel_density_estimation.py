"""Validator for kernel_density_estimation: log_density of the (normalised) kernel density estimate
    f(q) = 1/N * sum_i K_h(q - x_i)           (K_h integrates to 1 over R^d)
at every query point, for the kernels gaussian, tophat, epanechnikov, exponential, linear, cosine
(same kernel definitions as sklearn.neighbors.KernelDensity).

The exact values are computed with a brute-force float64 log-sum-exp implementation; the answer must agree to
1e-7 * (1 + |value|). Points where the density is exactly 0 (compact kernels, no data point within the bandwidth)
must be -inf; a finite value below log(1e-12 * normalisation) is also accepted there (the reference, sklearn's
kd-tree evaluation, returns such spurious floor values ~ -36 + log-normalisation for some of these points).

Known reference defects handled here (documented in DECISIONS.md): sklearn 1.6's cosine-kernel normalisation is wrong
for even dimension d (constant offset for d = 2, 6, 10, ...; NaN for d = 4, 8, 12, ...). The mathematically correct
normalisation is accepted, and so is the (finite) sklearn convention."""
import math
import numpy as np
from scipy.special import gammaln, logsumexp

RTOL = 1e-7
COMPACT = ('tophat', 'epanechnikov', 'linear', 'cosine')


def _log_factor(kernel, d, convention='true'):
    """log of the integral of the unnormalised kernel K(|x|) over R^d (with h = 1)."""
    pi = math.pi
    if kernel == 'gaussian':
        return 0.5 * d * math.log(2 * pi)
    logVn = 0.5 * d * math.log(pi) - math.lgamma(0.5 * d + 1)      # unit ball volume
    logSn = math.log(2.0) + 0.5 * d * math.log(pi) - math.lgamma(0.5 * d)  # unit sphere area
    if kernel == 'tophat':
        return logVn
    if kernel == 'epanechnikov':
        return logVn + math.log(2.0 / (d + 2.0))
    if kernel == 'exponential':
        return logSn + float(gammaln(d))
    if kernel == 'linear':
        return logVn - math.log(d + 1.0)
    if kernel == 'cosine':
        if convention == 'sklearn':
            factor = 0.0
            tmp = 2.0 / pi
            for k in range(1, d + 1, 2):
                factor += tmp
                tmp *= -(d - k) * (d - k - 1) * (2.0 / pi) ** 2
            if not factor > 0:
                return None
            return math.log(factor) + logSn
        from scipy.integrate import quad
        I = quad(lambda r: r ** (d - 1) * math.cos(0.5 * pi * r), 0.0, 1.0, epsabs=1e-300, epsrel=1e-12, limit=200)[0]
        return math.log(I) + logSn
    raise ValueError(kernel)


def _unnormalised_log_sums(X, Xq, kernel, h):
    """log( (1/N) sum_i K(|q - x_i| / h) ) with the unnormalised kernel K(u) (K(0) = 1); -inf where the sum is 0."""
    N, d = X.shape
    mu = X.mean(axis=0)
    Xc = X - mu
    Qc = Xq - mu
    xn = np.sum(Xc * Xc, axis=1)
    out = np.empty(Xq.shape[0])
    chunk = max(1, int(4e6 // max(N, 1)))
    for a in range(0, Xq.shape[0], chunk):
        q = Qc[a:a + chunk]
        d2 = np.sum(q * q, axis=1)[:, None] + xn[None, :] - 2.0 * (q @ Xc.T)
        np.maximum(d2, 0.0, out=d2)
        u2 = d2 / (h * h)
        with np.errstate(divide='ignore', invalid='ignore'):
            if kernel == 'gaussian':
                lk = -0.5 * u2
            elif kernel == 'exponential':
                lk = -np.sqrt(u2)
            else:
                u = np.sqrt(u2)
                inside = u < 1.0
                if kernel == 'tophat':
                    lk = np.where(inside, 0.0, -np.inf)
                elif kernel == 'epanechnikov':
                    lk = np.where(inside, np.log1p(-np.minimum(u2, 1.0)), -np.inf)
                elif kernel == 'linear':
                    lk = np.where(inside, np.log1p(-np.minimum(u, 1.0)), -np.inf)
                elif kernel == 'cosine':
                    lk = np.where(inside, np.log(np.cos(0.5 * np.pi * np.minimum(u, 1.0))), -np.inf)
                else:
                    raise ValueError(kernel)
        out[a:a + chunk] = logsumexp(lk, axis=1) - math.log(N)
    return out


def _matches(ld, S, shift, kernel, d):
    """ld: solution; S: unnormalised log sums; shift: log normalisation (negative of log factor, incl. h^-d)."""
    truth = S + shift
    zero = np.isneginf(S)
    fin = ~zero
    if np.any(np.abs(ld[fin] - truth[fin]) > RTOL * (1.0 + np.abs(truth[fin]))):
        return False
    if np.any(zero):
        floor = shift - 27.6   # unnormalised density below 1e-12
        v = ld[zero]
        if not np.all(np.isneginf(v) | (v <= floor)):
            return False
    return True


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['data_points'], dtype=np.float64)
        Xq = np.asarray(problem['query_points'], dtype=np.float64)
        kernel = problem['kernel']
        h = float(problem['bandwidth'])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1] or X.shape[0] == 0 or not (h > 0):
            return False
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        ld = np.asarray(solution['log_density'])
        if ld.dtype.kind not in 'fiu':
            return False
        ld = ld.astype(np.float64)
        if ld.shape != (Xq.shape[0],) or np.any(np.isnan(ld)) or np.any(ld == np.inf):
            return False
        d = X.shape[1]
        S = _unnormalised_log_sums(X, Xq, kernel, h)
        shift = -_log_factor(kernel, d, 'true') - d * math.log(h)
        if _matches(ld, S, shift, kernel, d):
            return True
        if kernel == 'cosine' and d % 2 == 0:
            lf = _log_factor(kernel, d, 'sklearn')
            if lf is not None:
                return _matches(ld, S, -lf - d * math.log(h), kernel, d)
        return False
    except Exception:
        return False
