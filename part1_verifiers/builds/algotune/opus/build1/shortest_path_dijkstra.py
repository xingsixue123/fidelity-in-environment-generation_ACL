"""Validator for shortest_path_dijkstra (all-pairs shortest paths, undirected).

A solution is accepted iff it is {"distance_matrix": D} with D an n x n array whose entries are real numbers
(int/float, python or numpy) or None / +inf for unreachable pairs, and
  * unreachable pairs (None/inf) are exactly the pairs scipy.sparse.csgraph.shortest_path(method="D",
    directed=False) reports as unreachable,
  * all other entries equal the true distance within 1e-6 * max(1, |d|) (weights are integers, so any wrong path
    differs by >= 1).
Strings, NaN, -inf and other objects are rejected.
"""
import math
import numbers
import warnings

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_TOL = 1e-6
_OK_TYPES = (int, float, np.integer, np.floating)


def _parse_matrix(dm, n):
    if dm is None or isinstance(dm, (str, bytes, bytearray, dict, set)):
        return None
    if isinstance(dm, np.ndarray) and dm.dtype.kind in "iuf":
        a = np.array(dm, dtype=np.float64, copy=True)
        return a if a.shape == (n, n) else None
    if not isinstance(dm, (list, tuple, np.ndarray)):
        return None
    rows = list(dm)
    if len(rows) != n:
        return None
    out = np.empty((n, n), dtype=np.float64)
    for i, row in enumerate(rows):
        if isinstance(row, np.ndarray):
            if row.dtype.kind in "iuf" and row.shape == (n,):
                out[i] = row
                continue
            row = row.tolist()
        if not isinstance(row, (list, tuple)):
            return None
        if len(row) != n:
            return None
        for j, e in enumerate(row):
            if e is None:
                out[i, j] = np.inf
            elif isinstance(e, _OK_TYPES) and not isinstance(e, (bool, np.bool_)):
                out[i, j] = float(e)
            else:
                return None
    return out


def _check(problem, solution):
    shape = tuple(int(v) for v in problem["shape"])
    n = shape[0]
    if len(shape) != 2 or shape[1] != n:
        return False
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = _parse_matrix(solution["distance_matrix"], n)
    if D is None or np.any(np.isnan(D)) or np.any(D == -np.inf):
        return False
    G = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
    ref = scipy.sparse.csgraph.shortest_path(csgraph=G, method="D", directed=False)
    ref_inf = np.isinf(ref)
    if np.any(np.isinf(D) != ref_inf):
        return False
    fin = ~ref_inf
    return bool(np.all(np.abs(D[fin] - ref[fin]) <= _TOL * np.maximum(1.0, np.abs(ref[fin]))))
