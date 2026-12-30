"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        x, q = _array(problem["data_points"]), _array(problem["query_points"])
        out = _array(solution["log_density"], (len(q),), finite=False)
        if np.any(np.isnan(out)) or np.any(np.isposinf(out)):
            return False
        if not len(q):
            return True
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]), atol=0, rtol=0)
        expected = model.fit(x).score_samples(q)
        finite = np.isfinite(expected)
        return bool(np.array_equal(np.isneginf(out), np.isneginf(expected))
                    and _close(out[finite], expected[finite], rtol=1e-7, atol=1e-6))
    except Exception:
        return False
