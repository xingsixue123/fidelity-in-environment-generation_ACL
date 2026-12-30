"""Standalone solution validator for shortest_path_dijkstra."""

import numpy as np
from numbers import Real


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        shape = tuple(problem["shape"])
        raw = solution["distance_matrix"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        a = np.asarray(raw, dtype=object)
        if a.shape != shape:
            return False
        # None is a missing path, not NaN (numpy's default float conversion).
        got = np.empty(shape, dtype=float)
        for idx in np.ndindex(shape):
            value = a[idx]
            if value is None:
                got[idx] = np.inf
            elif isinstance(value, Real) and not isinstance(value, (bool, np.bool_)):
                got[idx] = value
            else:
                return False
        if np.any(np.isnan(got)) or np.any(got < 0):
            return False
        G = csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
        target = shortest_path(G, method="D", directed=False)
        mask = np.isfinite(target)
        return (bool(np.array_equal(np.isposinf(got), np.isposinf(target))) and
                _close(got[mask], target[mask], rtol=1e-7, atol=1e-8))
    except Exception:
        return False
