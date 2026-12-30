"""Validator for ode_lotkavolterra.

The answer is [x, y] at t1 (list or array of 2 finite reals). It is accepted iff both populations are positive and
it agrees, component-wise, within |sol - ref| <= 1e-5 * |ref| + 1e-8 with either
  * a high-accuracy solution (DOP853, rtol = atol = 1e-12), or
  * the reference solution (RK45, rtol = atol = 1e-10; for long horizons it drifts by ~1e-6 relative, so it is
    accepted as well).
"""
import math
import numbers
import warnings

import numpy as np
from scipy.integrate import solve_ivp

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


_RTOL = 1e-5
_ATOL = 1e-8


def _integrate(problem, method, rtol, atol):
    p = problem["params"]
    alpha, beta, delta, gamma = (float(p[k]) for k in ("alpha", "beta", "delta", "gamma"))

    def rhs(t, z):
        x, y = z
        return np.array([alpha * x - beta * x * y, delta * x * y - gamma * y])

    y0 = np.asarray(problem["y0"], dtype=np.float64)
    sol = solve_ivp(rhs, [float(problem["t0"]), float(problem["t1"])], y0, method=method, rtol=rtol, atol=atol)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=np.float64)


def _close(a, b):
    return b is not None and bool(np.all(np.abs(a - b) <= _RTOL * np.abs(b) + _ATOL))


def _check(problem, solution):
    if isinstance(solution, dict):
        return False
    z = _as_real_array(solution)
    if z is None or z.size != 2 or z.ndim > 2:
        return False
    z = z.ravel()
    if np.any(z <= 0):
        return False
    if _close(z, _integrate(problem, "DOP853", 1e-12, 1e-12)):
        return True
    return _close(z, _integrate(problem, "RK45", 1e-10, 1e-10))
