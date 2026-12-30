"""Validator for eigenvectors_real.

A solution is accepted iff
  * it is a pair (eigenvalues, eigenvectors) given as a tuple/list of length 2,
  * eigenvalues: n finite reals, sorted in descending order, each within 1e-6 * ||A||_2 of the true spectrum
    (numpy.linalg.eigvalsh),
  * eigenvectors: an n x n real array whose ROWS are the eigenvectors (the layout of the reference); the
    column layout of the description's example (eigenvectors as columns) is accepted as well,
  * the vectors are orthonormal (max |V V^T - I| <= 1e-6) and every pair satisfies
    ||A v_i - lambda_i v_i|| <= 1e-6 * ||A||_2.
Any sign / any orthonormal basis of a repeated eigenvalue's eigenspace is accepted.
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
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    A = 0.5 * (A + A.T)
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    vals = _as_real_array(solution[0], shape=(n,))
    vecs = _as_real_array(solution[1], shape=(n, n))
    if vals is None or vecs is None:
        return False

    ref = np.linalg.eigvalsh(A)[::-1]
    scale = max(float(np.max(np.abs(ref))) if n else 0.0, 1e-12)
    tol = _TOL * scale

    if n > 1 and np.any(np.diff(vals) > 1e-12 * scale):
        return False                     # not sorted in descending order
    if np.any(np.abs(vals - ref) > tol):
        return False

    eye = np.eye(n)
    for Vm in (vecs, vecs.T):            # rows are eigenvectors (reference) / columns (description example)
        if np.max(np.abs(Vm @ Vm.T - eye), initial=0.0) > _TOL:
            continue
        R = A @ Vm.T - Vm.T * vals[None, :]
        if np.all(np.linalg.norm(R, axis=0) <= tol):
            return True
    return False
