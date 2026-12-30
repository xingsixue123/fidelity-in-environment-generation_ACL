"""Validator for the kernel density estimation task."""
import numpy as np
from sklearn.neighbors import KernelDensity


_ALLOWED_KERNELS = {"gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"}


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        Q = np.asarray(problem["query_points"], dtype=float)
        kernel = str(problem["kernel"]).lower()
        bandwidth = float(problem["bandwidth"])
        if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1]:
            return False
        if X.shape[0] == 0 or bandwidth <= 0.0 or not np.isfinite(bandwidth):
            return False
        if kernel not in _ALLOWED_KERNELS:
            return False
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        values = np.asarray(solution["log_density"], dtype=float)
        if values.shape != (Q.shape[0],):
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        ref = np.asarray(kde.score_samples(Q), dtype=float)

        ref_finite = np.isfinite(ref)
        ref_nan = np.isnan(ref)
        # NaN in the reference is a degenerate numerical result; matching NaN is
        # accepted, while NaN anywhere else is treated as an invalid output.
        if np.any(np.isnan(values) & ~ref_nan):
            return False
        if np.any(np.isposinf(values)):
            return False
        if np.any(np.isneginf(ref) != np.isneginf(values)):
            return False
        if np.any(ref_finite & ~np.isfinite(values)):
            return False
        if np.any(ref_finite):
            diff = np.abs(values[ref_finite] - ref[ref_finite])
            allowed = 1e-8 + 3e-5 * np.abs(ref[ref_finite])
            if np.any(diff > allowed):
                return False
        return True
    except Exception:
        return False
