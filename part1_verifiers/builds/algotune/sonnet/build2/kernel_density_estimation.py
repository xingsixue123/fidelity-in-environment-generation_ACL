"""Validator for kernel_density_estimation.

Two "truths" are computed per query point:
  * exact : brute-force float64 log-density (log-sum-exp over all data points), using sklearn's kernel normalisation
            constants (extracted from sklearn itself, so the definition of the density matches the reference);
  * ref   : the reference solution itself (sklearn KernelDensity with its default tree and atol=rtol=0), which is NOT
            exact for far-away queries (sklearn's tree pruning errs by up to ~10 in log-density where the density is
            ~e^-60 or smaller).
An answer entry is accepted if it matches the exact value OR the reference value (|diff| <= 1e-6 + 1e-7*|value|).
-inf must match -inf (compact-support kernels outside their support); NaN only where the truth itself is NaN
(sklearn's cosine-kernel normalisation yields NaN for dims >= 4); +inf is never accepted.
"""
import numpy as np

_ATOL = 1e-6
_RTOL = 1e-7


def _log_kernel(kernel, D2, h):
    """Unnormalised log kernel from squared distances."""
    with np.errstate(divide="ignore", invalid="ignore"):
        if kernel == "gaussian":
            return -0.5 * D2 / (h * h)
        D = np.sqrt(D2)
        u = D / h
        inside = u < 1.0
        if kernel == "tophat":
            return np.where(inside, 0.0, -np.inf)
        if kernel == "epanechnikov":
            return np.where(inside, np.log1p(-np.where(inside, u * u, 0.0)), -np.inf)
        if kernel == "exponential":
            return -u
        if kernel == "linear":
            return np.where(inside, np.log1p(-np.where(inside, u, 0.0)), -np.inf)
        if kernel == "cosine":
            return np.where(inside, np.log(np.cos(0.5 * np.pi * np.where(inside, u, 0.0))), -np.inf)
    raise ValueError("unknown kernel")


def _exact_log_density(X, Xq, kernel, h, log_norm):
    from scipy.special import logsumexp
    N, d = X.shape
    mu = X.mean(axis=0)
    Xc = X - mu
    Qc = Xq - mu
    Xn = np.einsum("ij,ij->i", Xc, Xc)
    Qn = np.einsum("ij,ij->i", Qc, Qc)
    out = np.empty(Xq.shape[0])
    step = max(1, int(1.5e7 // max(N, 1)))
    for s in range(0, Xq.shape[0], step):
        e = min(Xq.shape[0], s + step)
        D2 = Qn[s:e, None] + Xn[None, :] - 2.0 * (Qc[s:e] @ Xc.T)
        np.maximum(D2, 0.0, out=D2)
        with np.errstate(all="ignore"):
            out[s:e] = logsumexp(_log_kernel(kernel, D2, h), axis=1)
    return out - np.log(N) - log_norm


def _match(r, t):
    """Per-entry agreement of reported r with truth t (arrays)."""
    both_nan = np.isnan(t) & np.isnan(r)
    both_ninf = np.isneginf(t) & np.isneginf(r)
    fin = np.isfinite(t) & np.isfinite(r)
    close = np.zeros(r.shape, dtype=bool)
    if np.any(fin):
        close[fin] = np.abs(r[fin] - t[fin]) <= _ATOL + _RTOL * np.abs(t[fin])
    return both_nan | both_ninf | close


def _check(problem, solution):
    from sklearn.neighbors import KernelDensity

    X = np.asarray(problem["data_points"], dtype=float)
    Xq = np.asarray(problem["query_points"], dtype=float)
    kernel = problem["kernel"]
    h = float(problem["bandwidth"])
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1] or not h > 0:
        return False
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    raw = solution["log_density"]
    if isinstance(raw, (str, bytes, dict)) or raw is None:
        return False
    r = np.asarray(raw)
    if r.dtype == object or r.dtype.kind in "USVc":
        return False
    r = r.astype(float)
    nq = Xq.shape[0]
    if r.shape != (nq,):
        return False
    if np.any(r == np.inf):
        return False

    ref = KernelDensity(kernel=kernel, bandwidth=h).fit(X).score_samples(Xq)
    ok = _match(r, ref)
    if np.all(ok):
        return True
    z = np.zeros((1, X.shape[1]))
    log_norm = -float(KernelDensity(kernel=kernel, bandwidth=h).fit(z).score_samples(z)[0])
    exact = _exact_log_density(X, Xq, kernel, h, log_norm)
    ok = ok | _match(r, exact)
    return bool(np.all(ok))


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
