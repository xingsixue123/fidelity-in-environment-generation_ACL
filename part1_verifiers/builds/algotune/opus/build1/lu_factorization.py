"""Validator for lu_factorization.

A solution is accepted iff it is {"LU": {"P": ..., "L": ..., "U": ...}} with n x n finite real matrices such that
  * P is a permutation matrix (entries within 1e-6 of 0/1, exactly one 1 per row and column),
  * L is unit lower triangular (|diag - 1| <= 1e-6, strictly-upper entries <= 1e-6 * max|L|),
  * U is upper triangular (strictly-lower entries <= 1e-6 * max|U|),
  * A = P L U holds: ||P L U - A||_F <= 1e-6 * ||A||_F (convention of the description / scipy.linalg.lu).
Any valid pivoting (not only partial pivoting) is accepted as long as the reconstruction is accurate.
"""
import math
import numbers
import warnings

import numpy as np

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


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
        return False
    lu = solution["LU"]
    if not all(k in lu for k in ("P", "L", "U")):
        return False
    P = _as_real_array(lu["P"], shape=(n, n), allow_bool=True)
    L = _as_real_array(lu["L"], shape=(n, n))
    U = _as_real_array(lu["U"], shape=(n, n))
    if P is None or L is None or U is None:
        return False

    Pr = np.round(P)
    if np.any(np.abs(P - Pr) > _TOL) or np.any((Pr != 0) & (Pr != 1)):
        return False
    if n and (np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1)):
        return False

    if np.any(np.abs(np.diag(L) - 1.0) > _TOL):
        return False
    lscale = max(1.0, float(np.max(np.abs(L), initial=0.0)))
    if np.any(np.abs(np.triu(L, 1)) > _TOL * lscale):
        return False
    uscale = max(float(np.max(np.abs(U), initial=0.0)), 1e-300)
    if np.any(np.abs(np.tril(U, -1)) > _TOL * uscale):
        return False

    normA = float(np.linalg.norm(A))
    return float(np.linalg.norm(P @ L @ U - A)) <= _TOL * max(normA, 1e-300)
