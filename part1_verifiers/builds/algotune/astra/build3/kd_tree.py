"""Self-contained validator for kd_tree."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

import faiss


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    points = np.asarray(problem["points"], dtype=float)
    queries = np.asarray(problem["queries"], dtype=float)
    k = min(int(problem["k"]), len(points))
    shape = (len(queries), k)
    indices = _integers(solution["indices"], shape)
    distances = _array(solution["distances"], shape)
    if not np.all((indices >= 0) & (indices < len(points))) or not np.all(distances >= 0):
        return False
    if k > 1 and np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0):
        return False
    actual = np.linalg.norm(points[indices] - queries[:, None, :], axis=2)
    # FAISS evaluates squared norms in float32; cancellation can dominate a tiny
    # distance. Bound that roundoff in squared-distance units, before the sqrt.
    scale = np.sum(points[indices] ** 2, axis=2) + np.sum(queries ** 2, axis=1)[:, None]
    tolerance = 4e-7 * np.maximum(1.0, scale)
    if not np.all(np.abs(distances ** 2 - actual ** 2) <= tolerance + 2e-6 * actual ** 2):
        return False
    index = faiss.IndexFlatL2(points.shape[1])
    index.add(np.ascontiguousarray(points, dtype=np.float32))
    _, reference_indices = index.search(np.ascontiguousarray(queries, dtype=np.float32), k)
    expected = np.linalg.norm(points[reference_indices] - queries[:, None, :], axis=2)
    # Matching the ordered distance multiset accepts arbitrary choices at exact ties.
    return np.all(np.abs(actual ** 2 - expected ** 2) <= tolerance + 2e-6 * expected ** 2)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

