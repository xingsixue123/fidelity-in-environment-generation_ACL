"""Standalone solution validator for kernel_density_estimation."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        queries = np.asarray(problem["query_points"], dtype=float)
        got = _real(solution["log_density"], (len(queries),), finite=False)
        if np.any(np.isnan(got)) or np.any(np.isposinf(got)):
            return False
        if not len(queries):
            return True
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(np.asarray(problem["data_points"], dtype=float))
        target = model.score_samples(queries)
        finite = np.isfinite(target)
        return (bool(np.array_equal(np.isneginf(got), np.isneginf(target))) and
                _close(got[finite], target[finite], rtol=1e-7, atol=1e-7))
    except Exception:
        return False
