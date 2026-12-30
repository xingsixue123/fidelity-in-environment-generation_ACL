"""Numerical solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        raw = np.asarray(solution["log_density"])
        if raw.dtype.kind == "O":
            if not all(isinstance(x, Real) for x in raw.flat):
                return False
        elif raw.dtype.kind not in "biuf":
            return False
        actual = np.asarray(raw, dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        if actual.shape != (len(queries),) or np.any(np.isnan(actual)) or np.any(np.isposinf(actual)):
            return False
        if len(queries) == 0:
            return True
        model = KernelDensity(kernel=problem["kernel"], bandwidth=problem["bandwidth"], atol=0, rtol=0)
        model.fit(problem["data_points"])
        expected = model.score_samples(queries)
        if not np.array_equal(np.isneginf(actual), np.isneginf(expected)):
            return False
        finite = np.isfinite(expected)
        # Absolute log error measures relative density error, including tiny tails.
        return _near(actual[finite], expected[finite], rtol=0, atol=1e-6)
    except Exception:
        return False
