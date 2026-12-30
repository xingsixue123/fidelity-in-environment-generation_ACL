"""Validator for the kernel_density_estimation task."""

from __future__ import annotations

import numpy as np
from sklearn.neighbors import KernelDensity

_AVAILABLE_KERNELS = frozenset({"gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"})
_COMPACT_KERNELS = frozenset({"tophat", "epanechnikov", "linear", "cosine"})


def _parse_log_density(obj, length: int) -> np.ndarray | None:
    """Parse 1D array of real floats allowing -inf, rejecting NaN, +inf, bool, complex."""
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or np.iscomplexobj(obj):
            return None
        if np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer):
            arr = obj.astype(np.float64, copy=False)
            if np.any(np.isnan(arr)) or np.any(np.isposinf(arr)):
                return None
            return arr
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(
                    v, (int, float, np.integer, np.floating)
                ):
                    return None
                fv = float(v)
                if np.isnan(fv) or np.isposinf(fv):
                    return None
                vals.append(fv)
            return np.array(vals, dtype=np.float64)
        return None

    if len(obj) != length:
        return None
    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(
            v, (int, float, np.integer, np.floating)
        ):
            return None
        fv = float(v)
        if np.isnan(fv) or np.isposinf(fv):
            return None
        vals.append(fv)
    return np.array(vals, dtype=np.float64)


def is_solution(problem, solution) -> bool:
    """Validate KDE log-density evaluations against exact sklearn KernelDensity."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("data_points", "query_points", "kernel", "bandwidth"):
            if key not in problem:
                return False

        X = np.asarray(problem["data_points"], dtype=np.float64)
        X_q = np.asarray(problem["query_points"], dtype=np.float64)
        kernel = problem["kernel"]
        raw_bw = problem["bandwidth"]

        if not isinstance(kernel, str) or kernel not in _AVAILABLE_KERNELS:
            return False
        if isinstance(raw_bw, (bool, np.bool_)) or not isinstance(
            raw_bw, (int, float, np.integer, np.floating)
        ):
            return False
        bandwidth = float(raw_bw)
        if not np.isfinite(bandwidth) or bandwidth <= 0.0:
            return False

        if X.ndim != 2 or X.shape[0] == 0 or not np.all(np.isfinite(X)):
            return False

        if not isinstance(solution, dict) or "log_density" not in solution:
            return False

        if X_q.size == 0:
            cand = _parse_log_density(solution["log_density"], 0)
            return cand is not None

        if X_q.ndim != 2 or X_q.shape[1] != X.shape[1] or not np.all(np.isfinite(X_q)):
            return False

        n_q = X_q.shape[0]
        cand = _parse_log_density(solution["log_density"], n_q)
        if cand is None:
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        ref = np.asarray(kde.score_samples(X_q), dtype=np.float64)
        if ref.shape != (n_q,):
            return False

        ref_neginf = np.isneginf(ref)
        cand_neginf = np.isneginf(cand)

        # Check mismatches between -inf and finite entries (only permissible on exact support boundary).
        mismatch_inf = ref_neginf ^ cand_neginf
        if np.any(mismatch_inf):
            if kernel not in _COMPACT_KERNELS:
                return False
            for idx in np.flatnonzero(mismatch_inf):
                dists = np.linalg.norm(X - X_q[idx], axis=1)
                min_dist = float(np.min(dists))
                if abs(min_dist - bandwidth) > 1e-8 * max(1.0, bandwidth):
                    return False

        both_finite = (~ref_neginf) & (~cand_neginf)
        if np.any(both_finite):
            if not np.allclose(cand[both_finite], ref[both_finite], rtol=1e-4, atol=1e-4):
                return False

        return True
    except Exception:
        return False
