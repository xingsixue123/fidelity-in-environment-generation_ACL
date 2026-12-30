"""Validator for kernel_density_estimation.

The answer is compared element-wise with the benchmark reference (sklearn KernelDensity(kernel,
bandwidth).fit(X).score_samples(X_q), recomputed here): same length, non-finite values (-inf, and
NaN, which sklearn produces for the cosine kernel in high dimension) exactly where the reference has
them, and |x - ref| <= 1e-4 * |ref| + 1e-6 elsewhere.
(The owner's verdicts show the reference itself, not the mathematically exact KDE, is the yardstick.)
"""
import math

import numpy as np

_RTOL = 1e-4
_ATOL = 1e-6
_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _reference(problem):
    from sklearn.neighbors import KernelDensity

    X = np.array(problem["data_points"])
    Xq = np.array(problem["query_points"])
    kernel = problem["kernel"]
    bw = float(problem["bandwidth"])
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
        return None
    if Xq.shape[0] == 0:
        return np.zeros(0)
    if kernel not in _KERNELS or not (bw > 0):
        return None
    kde = KernelDensity(kernel=kernel, bandwidth=bw)
    kde.fit(X)
    return np.asarray(kde.score_samples(Xq), dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        ld = solution["log_density"]
        if ld is None or isinstance(ld, (str, bytes, dict)):
            return False
        try:
            arr = np.asarray(ld)
        except Exception:
            return False
        if arr.dtype.kind not in "iuf" or arr.ndim != 1:
            return False
        arr = arr.astype(float)
        ref = _reference(problem)
        if ref is None:
            return False
        if arr.shape != ref.shape:
            return False
        # non-finite entries must coincide with the reference's (NaN <-> NaN, -inf <-> -inf, ...)
        for test in (np.isnan, np.isneginf, np.isposinf):
            if np.any(test(arr) != test(ref)):
                return False
        m = np.isfinite(ref)
        if np.any(np.abs(arr[m] - ref[m]) > _RTOL * np.abs(ref[m]) + _ATOL):
            return False
        return True
    except Exception:
        return False
