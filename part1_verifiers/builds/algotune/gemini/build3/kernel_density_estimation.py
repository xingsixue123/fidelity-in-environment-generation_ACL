"""Validator for kernel_density_estimation."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import scipy.integrate
import scipy.special
from scipy.spatial.distance import cdist
from sklearn.neighbors import KernelDensity

_AVAILABLE_KERNELS = frozenset({"gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"})
_COMPACT_KERNELS = frozenset({"tophat", "epanechnikov", "linear", "cosine"})


def _parse_log_density(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 1 or arr.shape[0] != expected_len:
        return None
    if expected_len == 0:
        return np.empty(0, dtype=np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        if any(isinstance(v, (bool, np.bool_)) for v in obj):
            return None
    out = arr.astype(np.float64, copy=False)
    # Reject NaN and +inf (log density cannot be +inf for bandwidth > 0); -inf is valid
    if np.any(np.isnan(out)) or np.any(np.isposinf(out)):
        return None
    return out


def _exact_cosine_log_density(X: np.ndarray, X_q: np.ndarray, bw: float) -> np.ndarray:
    """Exact mathematical cosine KDE log-density in any dimension d >= 1."""
    n, d = X.shape
    log_surf = math.log(2.0) + 0.5 * d * math.log(math.pi) - float(scipy.special.gammaln(0.5 * d))
    radial, _ = scipy.integrate.quad(
        lambda r: math.cos(0.5 * math.pi * r) * (r ** (d - 1)),
        0.0,
        1.0,
        epsabs=1e-14,
        epsrel=1e-13,
    )
    log_norm = log_surf + math.log(radial) + d * math.log(bw)
    log_n = math.log(n)

    m = X_q.shape[0]
    out = np.full(m, -np.inf, dtype=np.float64)
    chunk = 256
    for start in range(0, m, chunk):
        end = min(start + chunk, m)
        u = cdist(X_q[start:end], X, metric="euclidean") / bw
        vals = np.where(u < 1.0, np.cos(0.5 * math.pi * np.minimum(u, 1.0)), 0.0)
        s = np.sum(vals, axis=1)
        pos = s > 0.0
        out[start:end] = np.where(pos, np.log(np.where(pos, s, 1.0)) - log_n - log_norm, -np.inf)
    return out


def _matches_reference(
    sol: np.ndarray,
    ref: np.ndarray,
    X: np.ndarray,
    X_q: np.ndarray,
    kernel: str,
    bw: float,
) -> bool:
    if np.any(np.isnan(ref)) or np.any(np.isposinf(ref)):
        return False

    both_neginf = np.isneginf(ref) & np.isneginf(sol)
    both_finite = np.isfinite(ref) & np.isfinite(sol)

    if np.any(both_finite):
        r_fin = ref[both_finite]
        s_fin = sol[both_finite]
        tol = 1e-4 * np.maximum(1.0, np.abs(r_fin)) + 1e-5
        if np.any(np.abs(s_fin - r_fin) > tol):
            return False

    mismatch_inf = ~(both_neginf | both_finite)
    if np.any(mismatch_inf):
        if kernel not in _COMPACT_KERNELS:
            return False
        # Allow -inf vs finite discrepancy ONLY if a data point lies right on the support boundary r == bw
        bad_indices = np.where(mismatch_inf)[0]
        for idx in bad_indices:
            dists = np.linalg.norm(X - X_q[idx], axis=1)
            min_dist = float(np.min(dists))
            if abs(min_dist - bw) > 1e-6 * bw:
                return False

    return True


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("data_points", "query_points", "kernel", "bandwidth"):
            if key not in problem:
                return False
        if "error" in solution or "log_density" not in solution:
            return False

        X = np.asarray(problem["data_points"], dtype=np.float64)
        X_q = np.asarray(problem["query_points"], dtype=np.float64)
        kernel = problem["kernel"]
        bandwidth = problem["bandwidth"]

        if X.ndim != 2 or X.shape[0] == 0:
            return False
        if not np.all(np.isfinite(X)):
            return False
        if not isinstance(kernel, str) or kernel not in _AVAILABLE_KERNELS:
            return False
        if isinstance(bandwidth, (bool, np.bool_)) or not isinstance(bandwidth, (int, float, np.integer, np.floating)):
            return False
        bw = float(bandwidth)
        if not math.isfinite(bw) or bw <= 0.0:
            return False

        # Handle empty query_points (both [] with shape (0,) and np.empty((0, dims)))
        if X_q.size == 0 and (X_q.ndim == 1 or (X_q.ndim == 2 and X_q.shape[0] == 0)):
            sol_arr = _parse_log_density(solution["log_density"], 0)
            return sol_arr is not None
        if X_q.ndim != 2 or X.shape[1] != X_q.shape[1] or not np.all(np.isfinite(X_q)):
            return False

        sol = _parse_log_density(solution["log_density"], X_q.shape[0])
        if sol is None:
            return False

        if kernel == "cosine":
            # Exact analytical cosine KDE avoids sklearn's cosine normalization bug (which returns NaN for
            # d = 4, 8, 12, ... and d >= 23, and a shifted constant for d = 2, 6, 10, ...).
            exact_ref = _exact_cosine_log_density(X, X_q, bw)
            if _matches_reference(sol, exact_ref, X, X_q, kernel, bw):
                return True
            # Also accept sklearn's finite (non-NaN) output for consistency with reference solve()
            kde = KernelDensity(kernel=kernel, bandwidth=bw)
            kde.fit(X)
            sk_ref = kde.score_samples(X_q)
            if not np.any(np.isnan(sk_ref)) and _matches_reference(sol, sk_ref, X, X_q, kernel, bw):
                return True
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bw)
        kde.fit(X)
        ref = kde.score_samples(X_q)
        return _matches_reference(sol, ref, X, X_q, kernel, bw)
    except Exception:
        return False
