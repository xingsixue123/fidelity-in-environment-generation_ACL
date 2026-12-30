"""Standalone validator; see DECISIONS.md for the acceptance policy."""
import numpy as np

_NUMERIC_TYPES = tuple(np.dtype(code).type for code in (
    'bool', 'int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
    'uint64', 'float16', 'float32', 'float64', 'longdouble',
    'complex64', 'complex128', 'clongdouble'))


def _plain(value, active=None):
    """Permit materialized data only; never call user conversion protocols."""
    t = type(value)
    if any(t is cls for cls in (int, float, complex, bool, str, bytes, type(None), np.str_)):
        return True
    if any(t is cls for cls in _NUMERIC_TYPES):
        return True
    if t is np.ndarray and value.dtype.kind in "biufcUS":
        return True
    if not any(t is cls for cls in (list, tuple, dict, np.ndarray)):
        return False
    if active is None:
        active = set()
    if id(value) in active or len(active) > 64:
        return False
    active.add(id(value))
    try:
        if t is dict:
            return all(type(k) is str and _plain(v, active) for k, v in value.items())
        if t is np.ndarray:
            return value.dtype.kind == "O" and all(_plain(v, active) for v in value.flat)
        return all(_plain(v, active) for v in value)
    finally:
        active.remove(id(value))


def _array(value, complex_ok=False, finite=True):
    a = np.asarray(value)
    allowed = "biufcUS" if complex_ok else "biuf"
    if a.dtype.kind == "O":
        for v in a.flat:
            if type(v) in (int, float, bool) or (complex_ok and type(v) in (complex, str)):
                continue
            if type(v).__module__ == "numpy" and isinstance(v, (np.number, np.bool_)):
                if complex_ok or not np.iscomplexobj(v):
                    continue
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in allowed:
        raise ValueError("Invalid numeric dtype")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution):
            return False
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

def _check(problem, solution):
    points = _array(problem['points'])
    ids = _array(solution['hull_vertices'])
    hull = _array(solution['hull_points'])
    if ids.ndim != 1 or len(ids) < 3 or hull.shape != (len(ids), 2):
        return False
    if np.any(ids != np.rint(ids)) or np.any(ids < 0) or np.any(ids >= len(points)):
        return False
    ids = ids.astype(np.intp)
    if len(np.unique(ids)) != len(ids) or len(np.unique(hull, axis=0)) != len(hull):
        return False
    if not np.allclose(hull, points[ids], rtol=1e-5, atol=1e-6):
        return False
    edges = np.roll(hull, -1, axis=0) - hull
    next_edges = np.roll(edges, -1, axis=0)
    if np.any(edges[:, 0] * next_edges[:, 1] - edges[:, 1] * next_edges[:, 0] < 0):
        return False
    # Positive area rules out collapsed polygons and repeated windings.
    area = np.sum(hull[:, 0] * np.roll(hull[:, 1], -1) - hull[:, 1] * np.roll(hull[:, 0], -1))
    if area <= 0:
        return False
    for p, e in zip(hull, edges):
        delta = points - p
        if np.any(e[0] * delta[:, 1] - e[1] * delta[:, 0] < -1e-9):
            return False
    return True
