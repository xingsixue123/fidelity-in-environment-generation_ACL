"""Standalone solution validator for convex_hull."""
import numpy as np


def _data(value, strings=False, none=False, depth=0):
    """Admit materialized builtin data only, without invoking user protocols."""
    if depth > 64:
        raise ValueError("Nested or cyclic data")
    t = type(value)
    if t is np.ndarray:
        if value.dtype.kind in "biufc" or (strings and value.dtype.kind in "US"):
            return value
        if value.dtype.kind == "O":
            return _data(value.tolist(), strings, none, depth + 1)
        raise ValueError("Unsupported array dtype")
    if t in (list, tuple):
        return [_data(v, strings, none, depth + 1) for v in value]
    if t in (bool, int, float, complex):
        return value
    if isinstance(value, np.generic) and t.__module__ == "numpy" and value.dtype.kind in "biufc":
        return value
    if strings and t is str:
        return value
    if none and value is None:
        return value
    raise ValueError("Not materialized numeric data")


def _array(value, shape=None, *, complex_ok=False, finite=True):
    raw = np.asarray(_data(value, strings=complex_ok))
    if not complex_ok and raw.dtype.kind not in "biuf":
        raise ValueError("Expected real numbers")
    a = np.array(raw, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite answer")
    return a


def _ints(value, shape=None, *, integral_floats=False):
    clean = _data(value)
    allowed = "iuf" if integral_floats else "iu"
    def valid_types(v):
        if type(v) is list:
            return all(valid_types(item) for item in v)
        if type(v) is np.ndarray:
            return v.dtype.kind in allowed or v.size == 0
        if type(v) is int or (integral_floats and type(v) is float):
            return True
        return isinstance(v, np.generic) and v.dtype.kind in allowed
    if not valid_types(clean):
        raise ValueError("Expected integer indices, without booleans")
    a = np.asarray(clean)
    if a.size == 0 and type(value) in (list, tuple):
        a = a.astype(np.int64)
    if a.dtype.kind not in ("iuf" if integral_floats else "iu"):
        raise ValueError("Expected integer indices")
    if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(a < -(2**63)) or np.any(a >= 2**63):
        raise ValueError("Index overflow")
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong index shape")
    return a.astype(np.int64)


def _dict(value):
    if type(value) is not dict or any(type(k) is not str for k in value):
        raise ValueError("Expected a plain string-keyed dictionary")
    return value


def _cross(a, b):
    return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem['points'], dtype=float)
        s = _dict(solution)
        ids = _ints(s['hull_vertices'], integral_floats=True)
        if ids.ndim != 1 or len(ids) < 3 or len(np.unique(ids)) != len(ids):
            return False
        if np.any(ids < 0) or np.any(ids >= len(P)):
            return False
        H = _array(s['hull_points'], (len(ids), 2))
        if not np.allclose(H, P[ids], rtol=1e-5, atol=1e-6):
            return False
        if len(np.unique(H, axis=0)) != len(H):
            return False
        edges = np.roll(H, -1, axis=0) - H
        if np.any(_cross(edges, np.roll(edges, -1, axis=0)) < 0):
            return False
        # Positive area rules out a collapsed polygon; all hull vertices must
        # also be in the intersection of its supporting half-planes.
        if np.sum(_cross(H - H[0], np.roll(H, -1, axis=0) - H[0])) <= 0:
            return False
        for p, edge in zip(H, edges):
            if np.any(_cross(edge, P - p) < -1e-9) or np.any(_cross(edge, H - p) < -1e-9):
                return False
        return True
    except Exception:
        return False
