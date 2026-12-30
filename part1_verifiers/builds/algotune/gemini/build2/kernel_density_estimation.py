import math
from numbers import Real
import numpy as np
from scipy.integrate import quad
from scipy.spatial.distance import cdist
from scipy.special import gammaln
from sklearn.neighbors import KernelDensity

_AVAILABLE_KERNELS = {"gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"}


def _parse_log_density(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64, copy=False)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        if expected_len == 0:
            return np.empty((0,), dtype=np.float64)
        arr_raw = np.asarray(obj)
        if arr_raw.ndim != 1 or arr_raw.shape[0] != expected_len:
            return None
        if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
            return None
        arr = arr_raw.astype(np.float64, copy=False)
    else:
        return None
    # Allow -inf (zero density for compact kernels), forbid NaN and +inf
    if np.any(np.isnan(arr)) or np.any(np.isposinf(arr)):
        return None
    return arr


def _exact_cosine_log_density(X: np.ndarray, X_q: np.ndarray, bandwidth: float) -> np.ndarray:
    """Exact cosine-kernel KDE log-density in arbitrary dimension d (avoids sklearn's even-d NaN/sign bug)."""
    n_pts, d = X.shape
    n_q = X_q.shape[0]
    # Normalization constant: C_d = S_{d-1} * integral_0^1 r^{d-1} cos(pi/2 * r) dr
    # Substitute t = r^d => integral = (1/d) * integral_0^1 cos(pi/2 * t^{1/d}) dt (accurate up to high d)
    log_S = math.log(2.0) + 0.5 * d * math.log(math.pi) - float(gammaln(0.5 * d))
    I_val, _ = quad(lambda t: math.cos(0.5 * math.pi * (t ** (1.0 / d))), 0.0, 1.0, epsabs=1e-13, epsrel=1e-13)
    log_norm = log_S + math.log(I_val / d) + d * math.log(bandwidth) + math.log(n_pts)

    out = np.full(n_q, -np.inf, dtype=np.float64)
    chunk_size = max(1, min(n_q, 2_000_000 // max(1, n_pts)))
    half_pi = 0.5 * math.pi
    for start in range(0, n_q, chunk_size):
        end = min(n_q, start + chunk_size)
        u = cdist(X_q[start:end], X, metric="euclidean") / bandwidth
        inside = u < 1.0
        k_vals = np.where(inside, np.cos(half_pi * np.where(inside, u, 0.0)), 0.0)
        s = np.sum(k_vals, axis=1)
        pos = s > 0.0
        if np.any(pos):
            out_chunk = np.full(end - start, -np.inf, dtype=np.float64)
            out_chunk[pos] = np.log(s[pos]) - log_norm
            out[start:end] = out_chunk
    return out


def _matches_ref(sol_ld: np.ndarray, ref_ld: np.ndarray) -> bool:
    if np.any(np.isnan(ref_ld)) or np.any(np.isposinf(ref_ld)):
        return False
    ref_neginf = np.isneginf(ref_ld)
    sol_neginf = np.isneginf(sol_ld)
    if not np.array_equal(ref_neginf, sol_neginf):
        return False
    finite_mask = ~ref_neginf
    if np.any(finite_mask):
        if not np.allclose(sol_ld[finite_mask], ref_ld[finite_mask], rtol=1e-5, atol=1e-5):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("data_points", "query_points", "kernel", "bandwidth"):
            if key not in problem:
                return False

        X = np.asarray(problem["data_points"], dtype=np.float64)
        X_q = np.asarray(problem["query_points"], dtype=np.float64)
        kernel = problem["kernel"]
        bandwidth = problem["bandwidth"]

        if X.ndim != 2 or X.shape[0] == 0 or not np.all(np.isfinite(X)):
            return False
        if X_q.ndim == 1 and X_q.size == 0:
            X_q = X_q.reshape((0, X.shape[1]))
        if X_q.ndim != 2 or X_q.shape[1] != X.shape[1] or not np.all(np.isfinite(X_q)):
            return False
        if isinstance(bandwidth, (bool, np.bool_)) or not isinstance(bandwidth, Real) or float(bandwidth) <= 0.0:
            return False
        bandwidth = float(bandwidth)
        if not np.isfinite(bandwidth):
            return False
        if not isinstance(kernel, str) or kernel not in _AVAILABLE_KERNELS:
            return False

        if "log_density" not in solution:
            return False
        n_queries = X_q.shape[0]
        sol_ld = _parse_log_density(solution["log_density"], n_queries)
        if sol_ld is None:
            return False
        if n_queries == 0:
            return True

        if kernel == "cosine":
            ref_exact = _exact_cosine_log_density(X, X_q, bandwidth)
            if _matches_ref(sol_ld, ref_exact):
                return True
            # Also accept sklearn's finite (non-NaN) cosine output for dimensions where sklearn's
            # normalization constant differs but does not produce NaN (e.g. d=2, 6, 10, 15).
            kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
            kde.fit(X)
            ref_sk = kde.score_samples(X_q)
            return _matches_ref(sol_ld, ref_sk)

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        ref_ld = kde.score_samples(X_q)
        return _matches_ref(sol_ld, ref_ld)
    except Exception:
        return False
