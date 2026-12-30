import math
import numpy as np

_RTOL = 4e-5
_ATOL = 1e-5
_KERNELS = ('gaussian', 'tophat', 'epanechnikov', 'exponential', 'linear', 'cosine')


def _sklearn_reference(X, Q, kernel, h):
    from sklearn.neighbors import KernelDensity
    kde = KernelDensity(kernel=kernel, bandwidth=h)
    kde.fit(X)
    return np.asarray(kde.score_samples(Q), dtype=float)


def _log_norm0(kernel, d, h):
    """log of 1 / (h^d * integral of the unit-bandwidth kernel over R^d) = log-density of a single point at itself."""
    lvd = 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d + 1.0)      # log volume of the unit ball
    if kernel == 'gaussian':
        ln = 0.5 * d * math.log(2.0 * math.pi)
    elif kernel == 'tophat':
        ln = lvd
    elif kernel == 'epanechnikov':
        ln = lvd + math.log(2.0 / (d + 2.0))
    elif kernel == 'exponential':
        ln = lvd + math.lgamma(d + 1.0)
    elif kernel == 'linear':
        ln = lvd - math.log(d + 1.0)
    else:  # cosine: S_{d-1} * int_0^1 r^(d-1) cos(pi r / 2) dr
        x, w = np.polynomial.legendre.leggauss(300)
        r = 0.5 * (x + 1.0)
        integral = 0.5 * float(np.sum(w * r ** (d - 1) * np.cos(0.5 * np.pi * r)))
        ln = math.log(2.0) + 0.5 * d * math.log(math.pi) - math.lgamma(0.5 * d) + math.log(integral)
    return -ln - d * math.log(h)


def _exact(X, Q, kernel, h):
    """Exact log KDE (direct summation) for the queries Q."""
    n, d = X.shape
    norm0 = _log_norm0(kernel, d, h)
    out = np.empty(Q.shape[0])
    X2 = np.sum(X * X, axis=1)
    for s in range(0, Q.shape[0], 256):
        q = Q[s:s + 256]
        D2 = np.maximum(np.sum(q * q, axis=1)[:, None] + X2[None, :] - 2.0 * (q @ X.T), 0.0)
        D = np.sqrt(D2)
        u = D / h
        with np.errstate(divide='ignore', invalid='ignore'):
            if kernel == 'gaussian':
                lk = -0.5 * u * u
            elif kernel == 'exponential':
                lk = -u
            elif kernel == 'tophat':
                lk = np.where(u < 1.0, 0.0, -np.inf)
            elif kernel == 'epanechnikov':
                lk = np.where(u < 1.0, np.log(np.maximum(1.0 - u * u, 1e-300)), -np.inf)
            elif kernel == 'linear':
                lk = np.where(u < 1.0, np.log(np.maximum(1.0 - u, 1e-300)), -np.inf)
            else:  # cosine
                lk = np.where(u < 1.0, np.log(np.maximum(np.cos(0.5 * np.pi * u), 1e-300)), -np.inf)
        m = np.max(lk, axis=1)
        mm = np.where(np.isfinite(m), m, 0.0)
        with np.errstate(divide='ignore'):
            lse = np.where(np.isfinite(m), mm + np.log(np.sum(np.exp(lk - mm[:, None]), axis=1)), -np.inf)
        out[s:s + 256] = lse - np.log(n) + norm0
    return out


def _no_neighbor(X, Q, h):
    """True for queries with no data point at distance < h (margin-safe)."""
    X2 = np.sum(X * X, axis=1)
    res = np.empty(Q.shape[0], dtype=bool)
    for s in range(0, Q.shape[0], 256):
        q = Q[s:s + 256]
        D2 = np.sum(q * q, axis=1)[:, None] + X2[None, :] - 2.0 * (q @ X.T)
        scale = np.sum(q * q, axis=1)[:, None] + X2[None, :] + 1e-300
        res[s:s + 256] = np.all(D2 > h * h * (1 + 1e-9) + 1e-9 * scale, axis=1)
    return res


def _is_solution_impl(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        if 'error' in solution:
            return False
        ld = solution['log_density']
        if isinstance(ld, (str, bytes, dict)) or ld is None:
            return False
        sol = np.asarray(ld)
        if sol.dtype.kind not in 'fiu':
            return False
        sol = sol.astype(float)

        X = np.asarray(problem['data_points'], dtype=float)
        Q = np.asarray(problem['query_points'], dtype=float)
        kernel = problem['kernel']
        h = float(problem['bandwidth'])
        if kernel not in _KERNELS or not (h > 0) or not np.isfinite(h):
            return False
        if X.ndim != 2 or Q.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Q.shape[1]:
            return False
        if Q.shape[0] == 0:
            return sol.size == 0
        if sol.ndim != 1 or sol.shape[0] != Q.shape[0]:
            return False

        ref = _sklearn_reference(X, Q, kernel, h)
        ok = np.zeros(Q.shape[0], dtype=bool)

        fin = np.isfinite(ref)
        sf = np.isfinite(sol)
        ok[fin] = sf[fin] & (np.abs(sol[fin] - ref[fin]) <= _ATOL + _RTOL * np.abs(ref[fin]))
        neg = np.isneginf(ref)
        ok[neg] = np.isneginf(sol[neg])
        pos = np.isposinf(ref)
        ok[pos] = np.isposinf(sol[pos])
        nan = np.isnan(ref)
        ok[nan] = np.isnan(sol[nan])          # the reference itself is NaN there (sklearn artifact): NaN accepted

        # Positions where the sklearn reference is unreliable (NaN, or finite although no data point lies within the
        # support of a compact kernel): additionally accept the exactly computed value.
        alt = nan.copy()
        rej_fin = fin & ~ok
        if kernel == 'cosine':
            # sklearn's cosine normalisation is wrong for even dimensions and NaN for large ones: if it disagrees with
            # the analytic constant, the exactly computed value is accepted as well.
            z = np.zeros((1, X.shape[1]))
            sk0 = float(_sklearn_reference(z, z, kernel, h)[0])
            an0 = _log_norm0(kernel, X.shape[1], h)
            if not (abs(sk0 - an0) <= 1e-6 * max(1.0, abs(an0))):
                alt[:] = True
        if rej_fin.any() and kernel not in ('gaussian', 'exponential'):
            alt |= rej_fin & _no_neighbor(X, Q, h)
        alt &= ~ok | nan
        if alt.any():
            idx = np.nonzero(alt)[0]
            ex = _exact(X, Q[idx], kernel, h)
            sv = sol[idx]
            with np.errstate(invalid='ignore'):
                good = np.where(np.isfinite(ex), np.isfinite(sv) & (np.abs(sv - ex) <= _ATOL + _RTOL * np.abs(ex)),
                                np.isneginf(ex) & np.isneginf(sv))
            ok[idx] |= good
        return bool(ok.all())
    except Exception:
        return False


# --- BLAS oversubscription on busy many-core machines can make dense linear algebra orders of magnitude slower;
# run the check on a single BLAS thread when threadpoolctl (a scikit-learn dependency) is available.
try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    import contextlib
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        with _single_thread():
            return bool(_is_solution_impl(problem, solution))
    except Exception:
        return False
