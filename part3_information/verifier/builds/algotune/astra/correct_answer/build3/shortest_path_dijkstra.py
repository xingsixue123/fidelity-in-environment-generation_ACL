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

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


def is_solution(problem, solution) -> bool:
    try:
        shape = tuple(problem["shape"])
        raw = np.asarray(solution["distance_matrix"], dtype=object)
        if raw.shape != shape:
            return False
        # None has only the advertised meaning of unreachable; NaN never does.
        raw = raw.copy()
        for index, value in np.ndenumerate(raw):
            if value is None:
                raw[index] = float("inf")
        out = _array(raw, shape, finite=False)
        if np.any(np.isnan(out)) or np.any(np.isneginf(out)):
            return False
        graph = csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        expected = dijkstra(graph, directed=False)
        finite = np.isfinite(expected)
        return bool(np.array_equal(np.isposinf(out), np.isposinf(expected))
                    and _close(out[finite], expected[finite], rtol=1e-8, atol=1e-8))
    except Exception:
        return False
