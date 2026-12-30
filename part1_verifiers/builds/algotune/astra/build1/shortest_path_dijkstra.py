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

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        raw = np.asarray(solution["distance_matrix"], dtype=object)
        shape = tuple(problem["shape"])
        if raw.shape != shape:
            return False
        actual = np.empty(shape, dtype=float)
        for index in np.ndindex(shape):
            value = raw[index]
            if value is None:
                actual[index] = np.inf
            elif isinstance(value, Real):
                actual[index] = float(value)
            else:
                return False
        if np.any(np.isnan(actual)) or np.any(np.isneginf(actual)):
            return False
        graph = csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        expected = shortest_path(graph, method="D", directed=False)
        if not np.array_equal(np.isposinf(actual), np.isposinf(expected)):
            return False
        finite = np.isfinite(expected)
        return _near(actual[finite], expected[finite], rtol=1e-7, atol=1e-8)
    except Exception:
        return False
