"""Standalone solution validator for kd_tree."""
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


import faiss


def _validate(problem, solution):
    P, Q = _array(problem['points']), _array(problem['queries'])
    k = min(int(problem['k']), len(P))
    index = faiss.IndexFlatL2(P.shape[1])
    index.add(P.astype(np.float32))
    def check(queries, ikey, dkey):
        ids = _indices(solution[ikey], (len(queries), k), len(P))
        distances = _array(solution[dkey], ids.shape)
        if k == 0:
            return True
        if np.any(distances < 0) or np.any(np.diff(distances, axis=1) < -1e-7):
            return False
        if k > 1 and np.any(np.diff(np.sort(ids, axis=1), axis=1) == 0):
            return False
        true_sq = np.sum((P[ids] - queries[:, None, :]) ** 2, axis=2)
        nearest_sq, _ = index.search(queries.astype(np.float32), k)
        # Faiss returns float32 squared L2; the prose also permits L2 itself.
        if not _close(true_sq, nearest_sq, rtol=1e-5, atol=2e-6):
            return False
        return (_close(distances, true_sq, rtol=1e-5, atol=2e-6)
                or _close(distances, np.sqrt(true_sq), rtol=1e-5, atol=2e-6))
    if not check(Q, 'indices', 'distances'):
        return False
    if problem.get('distribution') == 'hypercube_shell':
        B = np.array([q for _ in range(P.shape[1]) for q in (np.zeros(P.shape[1]), np.ones(P.shape[1]))])
        return check(B, 'boundary_indices', 'boundary_distances')
    return True
