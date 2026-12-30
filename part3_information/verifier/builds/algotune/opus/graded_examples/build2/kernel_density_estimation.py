"""Validator for kernel_density_estimation.

The expected log-densities are those of the benchmark reference, sklearn.neighbors.KernelDensity(kernel, bandwidth)
fitted on data_points and evaluated with score_samples(query_points) (sklearn's kernel normalisations and its
tree-based evaluation define the target, including -inf where it reports zero density and NaN where its kernel
normalisation is undefined).  The solution's "log_density" must have one value per query point and match the
reference elementwise with numpy.isclose(rtol=1e-4, atol=1e-8, equal_nan=True) (so -inf must match -inf).
"""
from numbers import Real

import numpy as np

_RTOL = 1e-4
_ATOL = 1e-8
_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _reference(problem):
    from sklearn.neighbors import KernelDensity
    X = np.array(problem["data_points"])
    Xq = np.array(problem["query_points"])
    kernel = problem["kernel"]
    bw = problem["bandwidth"]
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0:
        return None
    if Xq.shape[0] == 0:
        return np.zeros(0)
    if X.shape[1] != Xq.shape[1]:
        return None
    if not isinstance(bw, Real) or bw <= 0 or kernel not in _KERNELS:
        return None
    kde = KernelDensity(kernel=kernel, bandwidth=float(bw))
    kde.fit(X)
    with np.errstate(all="ignore"):
        return np.asarray(kde.score_samples(Xq), dtype=float)


def _check(problem, solution):
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    ld = solution["log_density"]
    if ld is None or isinstance(ld, (str, bytes, dict)):
        return False
    a = np.asarray(ld)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return False
    a = a.astype(float)
    ref = _reference(problem)
    if ref is None:
        return False
    if a.shape != ref.shape:
        return False
    if np.any(np.isposinf(a)):
        return False
    with np.errstate(all="ignore"):
        ok = np.isclose(a, ref, rtol=_RTOL, atol=_ATOL, equal_nan=True)
    return bool(np.all(ok))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
