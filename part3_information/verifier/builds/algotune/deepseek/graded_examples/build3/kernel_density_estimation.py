import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        Q = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1]:
            return False
        if X.shape[0] == 0 or not (bandwidth > 0):
            return False
        if kernel not in ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"):
            return False
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        vals = np.asarray(solution["log_density"], dtype=float)
        if vals.shape != (Q.shape[0],):
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        ref = np.asarray(kde.score_samples(Q), dtype=float)
        if ref.shape != vals.shape:
            return False

        # NaN / -inf (degenerate reference values) must be matched position-wise.
        a_nan = np.isnan(vals)
        b_nan = np.isnan(ref)
        if np.any(a_nan != b_nan):
            return False
        # -inf (zero density) must be matched exactly.
        a_neg = np.isneginf(vals)
        b_neg = np.isneginf(ref)
        if np.any(a_neg != b_neg):
            return False
        finite = np.isfinite(ref)
        if np.any(finite):
            diff = np.abs(vals[finite] - ref[finite])
            tol = 1e-6 * np.maximum(1.0, np.abs(ref[finite]))
            if np.any(diff > tol):
                return False
        return True
    except Exception:
        return False
