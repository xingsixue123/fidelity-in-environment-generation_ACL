"""Standalone solution validator for convex_hull."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from scipy.spatial import ConvexHull


def _validate(problem, solution):
    P = _array(problem['points'])
    raw = np.asarray(solution['hull_vertices'])
    if raw.ndim != 1:
        return False
    ids = _indices(raw, raw.shape, len(P))
    Q = _array(solution['hull_points'], (len(ids), 2))
    if len(set(ids.tolist())) != len(ids) or not _close(Q, P[ids], rtol=1e-9, atol=1e-10):
        return False
    if len(P) < 3 or np.linalg.matrix_rank(P - P[0]) < 2:
        unique = np.unique(P, axis=0)
        expected = unique if len(unique) < 2 else unique[[0, -1]]
        return len(Q) == len(expected) and np.array_equal(np.unique(P[ids], axis=0), expected)
    expected = P[ConvexHull(P).vertices]
    if len(expected) != len(ids):
        return False
    starts = np.flatnonzero(np.all(expected == P[ids[0]], axis=1))
    return len(starts) == 1 and np.array_equal(P[ids], np.roll(expected, -int(starts[0]), axis=0))
