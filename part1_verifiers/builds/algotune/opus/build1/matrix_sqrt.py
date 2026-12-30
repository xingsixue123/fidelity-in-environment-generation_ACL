"""Validator for matrix_sqrt (principal square root).

A solution is accepted iff it is {"sqrtm": {"X": M}} where M is an n x n matrix of finite complex numbers given as
numbers (complex/float/int, python or numpy) or as strings parseable by complex() such as "1+2j", and
  * X @ X = A:  ||X X - A||_F <= 1e-6 * max(||A||_F, ||X||_F^2),
  * X is the principal root: every eigenvalue of X has real part >= -1e-8 * max|eig(X)|
    (together with X^2 = A this characterises the principal square root uniquely when A has no eigenvalues on
    the closed negative real axis, which holds for the generated random complex matrices).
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


_RES_TOL = 1e-6
_EIG_TOL = 1e-8


def _to_complex(e):
    if isinstance(e, (bool, np.bool_)):
        raise ValueError
    if isinstance(e, str):
        return complex(e.strip())
    if isinstance(e, (numbers.Number, np.number)):
        return complex(e)
    raise ValueError


def _as_complex_matrix(x, n):
    if x is None or isinstance(x, (bytes, bytearray, dict, set, str)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.dtype.kind in "iufc":
        a = np.array(a, dtype=np.complex128, copy=True)
    elif a.dtype.kind in "OU":
        if a.shape != (n, n):
            return None
        a = np.array([_to_complex(e) for e in a.ravel().tolist()], dtype=np.complex128).reshape(n, n)
    else:
        return None
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"])
    if A.dtype.kind in "OU":
        A = np.array([_to_complex(e) for e in A.ravel().tolist()], dtype=np.complex128).reshape(A.shape)
    A = np.asarray(A, dtype=np.complex128)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict):
        return False
    if "X" not in solution["sqrtm"]:
        return False
    X = _as_complex_matrix(solution["sqrtm"]["X"], n)
    if X is None:
        return False
    if n == 0:
        return True

    normA = float(np.linalg.norm(A))
    normX = float(np.linalg.norm(X))
    res = float(np.linalg.norm(X @ X - A))
    if res > _RES_TOL * max(normA, normX * normX, 1e-300):
        return False

    ev = np.linalg.eigvals(X)
    emax = float(np.max(np.abs(ev)))
    return bool(np.all(ev.real >= -_EIG_TOL * max(emax, 1e-300)))
