import warnings
from numbers import Real

import numpy as np

# The reference answer is scikit-learn's KernelDensity (tree based) evaluated with the problem's kernel/bandwidth.
# The submitted log-densities are compared with it element-wise.
_RTOL = 4e-5
_ATOL = 1e-8
_KERNELS = ('gaussian', 'tophat', 'epanechnikov', 'exponential', 'linear', 'cosine')


def _reference(problem):
    from sklearn.neighbors import KernelDensity
    X = np.array(problem['data_points'], dtype=float)
    Xq = np.array(problem['query_points'], dtype=float)
    kernel = problem['kernel']
    bandwidth = problem['bandwidth']
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1]:
        raise ValueError("bad problem")
    if Xq.shape[0] == 0:
        return np.zeros(0)
    if not isinstance(bandwidth, Real) or bandwidth <= 0 or kernel not in _KERNELS:
        raise ValueError("bad problem")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with np.errstate(all="ignore"):
            kde = KernelDensity(kernel=kernel, bandwidth=float(bandwidth))
            kde.fit(X)
            return np.asarray(kde.score_samples(Xq), dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        raw = solution['log_density']
        a = np.asarray(raw)
        if a.dtype.kind not in 'fiu':
            return False
        a = a.astype(float)
        if a.ndim != 1 or a.shape[0] != np.asarray(problem['query_points']).shape[0]:
            return False
        ref = _reference(problem)
        if a.shape != ref.shape:
            return False

        # non-finite entries must agree exactly in kind and position (-inf = zero density, nan as the reference)
        for f in (np.isnan, np.isneginf, np.isposinf):
            if not np.array_equal(f(a), f(ref)):
                return False
        fin = np.isfinite(ref)
        if fin.any():
            d = np.abs(a[fin] - ref[fin])
            if np.any(d > _ATOL + _RTOL * np.abs(ref[fin])):
                return False
        return True
    except Exception:
        return False
