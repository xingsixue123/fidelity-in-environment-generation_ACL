"""Validator for kernel_density_estimation: log_density (one value per query point) must equal the log of the kernel
density estimate  log( (1/N) * sum_j K_h(x_q - x_j) )  for the given kernel and bandwidth (gaussian, tophat,
epanechnikov, exponential, linear, cosine; kernels normalised to integrate to one, as sklearn does).

Two references are accepted (the whole vector must match one of them, tolerance |a - b| <= 1e-6 + 1e-6*|b|):
  1. the EXACT estimate, computed here by direct summation (log-sum-exp).  The cosine normalisation constant is obtained
     by numerical integration;
  2. the output of the task's reference implementation, sklearn.neighbors.KernelDensity(kernel, bandwidth).score_samples.
     sklearn is not exact: its tree code (even with atol = rtol = 0) is off by several nats for high-dimensional gaussian
     data and returns finite values where compact kernels have exactly zero density, and its cosine normalisation
     constant is wrong for even dimensions (and unstable for d >= 14).  Since solvers may legitimately reproduce the
     reference, its output is accepted too.
Queries whose density is exactly zero (compact kernels, nothing within the bandwidth) must be -inf in the exact
reference.  NaN / +inf in the answer are rejected."""
import math
import numpy as np


def _log_vn(n):
    return 0.5 * n * math.log(math.pi) - math.lgamma(0.5 * n + 1.0)


def _log_sn(n):
    return math.log(2.0 * math.pi) + _log_vn(n - 1)


_COS_CACHE = {}


def _cosine_log_norm(d):
    """log of  S_{d-1} * int_0^1 cos(pi r / 2) r^(d-1) dr  (integral of the unnormalised cosine kernel over R^d)."""
    if d not in _COS_CACHE:
        from scipy.integrate import quad
        val, _ = quad(lambda r: math.cos(0.5 * math.pi * r) * r ** (d - 1), 0.0, 1.0, epsabs=0.0, epsrel=1e-13,
                      limit=500)
        _COS_CACHE[d] = math.log(val) + _log_sn(d - 1)
    return _COS_CACHE[d]


def _log_kernel_norm(h, d, kernel):
    """log of 1 / (normalisation constant) as in sklearn: -factor - d*log(h)."""
    if kernel == 'gaussian':
        factor = 0.5 * d * math.log(2.0 * math.pi)
    elif kernel == 'tophat':
        factor = _log_vn(d)
    elif kernel == 'epanechnikov':
        factor = _log_vn(d) + math.log(2.0 / (d + 2.0))
    elif kernel == 'exponential':
        factor = _log_sn(d - 1) + math.lgamma(d)
    elif kernel == 'linear':
        factor = _log_vn(d) - math.log(d + 1.0)
    elif kernel == 'cosine':
        factor = _cosine_log_norm(d)
    else:
        raise ValueError(kernel)
    return -factor - d * math.log(h)


def _exact_log_density(X, Q, kernel, h):
    from scipy.spatial.distance import cdist
    from scipy.special import logsumexp
    N, d = X.shape
    out = np.empty(Q.shape[0])
    step = max(1, int(3e6 // max(N, 1)))
    lk_norm = _log_kernel_norm(h, d, kernel) - math.log(N)
    with np.errstate(divide='ignore', invalid='ignore'):
        for s in range(0, Q.shape[0], step):
            D = cdist(Q[s:s + step], X)
            u = D / h
            if kernel == 'gaussian':
                lk = -0.5 * u * u
            elif kernel == 'exponential':
                lk = -u
            else:
                inside = u < 1.0
                if kernel == 'tophat':
                    lk = np.where(inside, 0.0, -np.inf)
                elif kernel == 'epanechnikov':
                    lk = np.where(inside, np.log1p(-np.where(inside, u * u, 0.0)), -np.inf)
                elif kernel == 'linear':
                    lk = np.where(inside, np.log1p(-np.where(inside, u, 0.0)), -np.inf)
                elif kernel == 'cosine':
                    lk = np.where(inside, np.log(np.cos(0.5 * math.pi * np.where(inside, u, 0.0))), -np.inf)
                else:
                    raise ValueError(kernel)
            out[s:s + step] = logsumexp(lk, axis=1) + lk_norm
    return out


def _matches(a, ref):
    ref = np.asarray(ref, dtype=np.float64)
    if ref.shape != a.shape or np.any(np.isnan(ref)) or np.any(ref == np.inf):
        return False
    ninf_ref = np.isneginf(ref)
    if not np.array_equal(ninf_ref, np.isneginf(a)):
        return False
    fin = ~ninf_ref
    return bool(np.all(np.abs(a[fin] - ref[fin]) <= 1e-6 + 1e-6 * np.abs(ref[fin])))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=np.float64)
        Xq = np.asarray(problem['query_points'], dtype=np.float64)
        kernel = problem['kernel']
        bw = float(problem['bandwidth'])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
            return False
        if not (bw > 0) or not np.all(np.isfinite(X)) or not np.all(np.isfinite(Xq)):
            return False
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        ld = solution['log_density']
        if isinstance(ld, (str, bytes, dict)) or ld is None:
            return False
        a = np.asarray(ld)
        if a.dtype.kind == 'O':
            a = np.array(ld, dtype=np.float64)
        if a.dtype.kind not in 'iuf':
            return False
        a = a.astype(np.float64)
        m = Xq.shape[0]
        if a.shape != (m,):
            return False
        if np.any(np.isnan(a)) or np.any(a == np.inf):
            return False
        if m == 0:
            return True
        if _matches(a, _exact_log_density(X, Xq, kernel, bw)):
            return True
        # fall back to the task's reference implementation (sklearn)
        from sklearn.neighbors import KernelDensity
        with np.errstate(all='ignore'):
            ref_sk = KernelDensity(kernel=kernel, bandwidth=bw).fit(X).score_samples(Xq)
        return _matches(a, ref_sk)
    except Exception:
        return False
