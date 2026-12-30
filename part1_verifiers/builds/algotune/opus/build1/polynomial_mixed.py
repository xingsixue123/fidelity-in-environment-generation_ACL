"""Validator for polynomial_mixed.

The answer is the list of all roots (complex or real numbers, python or numpy, or a numpy array). It is accepted
iff it has exactly as many finite entries as numpy.roots returns, it is sorted by non-increasing real part
(tolerance 1e-6 * max(1, max|root|); ties are not checked further because conjugate pairs have equal real parts
only up to rounding) and either
  (A) it matches the reference roots (numpy.roots) as a multiset: after optimal pairing,
      ||roots - ref||_2 <= 1e-6 * ||ref||_2 (the description's "relative error tolerance of 1e-6"), or
  (B) it is a backward-stable root set: re-expanding a_0 * prod(x - z_i) reproduces every coefficient a_k up to
      1e-9 relative to the coefficients of a_0 * prod(x + |z_i|). This accepts more accurate root finders for
      high-degree, ill-conditioned polynomials where numpy.roots itself is off by more than 1e-6.
"""
import math
import numbers
import warnings

import numpy as np
from scipy.optimize import linear_sum_assignment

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


_RTOL = 1e-6
_BWD_TOL = 1e-9


def _as_complex_vector(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.dtype.kind in "iufc":
        a = np.array(a, dtype=np.complex128, copy=True)
    elif a.dtype.kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Number, np.number)):
                return None
            vals.append(complex(e))
        a = np.array(vals, dtype=np.complex128).reshape(a.shape)
    else:
        return None
    if a.ndim != 1 or not np.all(np.isfinite(a)):
        return None
    return a


def _backward_error(z, coeffs):
    a0 = coeffs[0]
    order = np.argsort(np.abs(z))
    c = np.poly(z[order]) * a0
    w = np.abs(np.poly(-np.abs(z[order]))) * abs(a0)
    w = np.maximum(w, np.abs(coeffs))
    if c.shape != coeffs.shape or not np.all(np.isfinite(c)) or not np.all(np.isfinite(w)) or np.any(w <= 0):
        return math.inf
    return float(np.max(np.abs(c - coeffs) / w))


def _check(problem, solution):
    coeffs = np.asarray(problem, dtype=np.float64).ravel()
    if isinstance(solution, dict):
        return False
    z = _as_complex_vector(solution)
    if z is None:
        return False
    ref = np.asarray(np.roots(coeffs), dtype=np.complex128)
    if z.size != ref.size:
        return False
    if z.size == 0:
        return True

    scale = max(1.0, float(np.max(np.abs(z))))
    if np.any(np.diff(z.real) > _RTOL * scale):
        return False                                    # not sorted in descending order of real part

    # (A) agreement with the reference roots, optimal pairing
    nref = float(np.linalg.norm(ref))
    tol = _RTOL * nref + 1e-12
    zs = np.array(sorted(z, key=lambda c: (c.real, c.imag), reverse=True))
    rs = np.array(sorted(ref, key=lambda c: (c.real, c.imag), reverse=True))
    if float(np.linalg.norm(zs - rs)) <= tol:
        return True
    cost = np.abs(z[:, None] - ref[None, :]) ** 2
    ri, ci = linear_sum_assignment(cost)
    if math.sqrt(float(cost[ri, ci].sum())) <= tol:
        return True

    # (B) backward stability w.r.t. the given coefficients
    lead = np.flatnonzero(coeffs != 0)
    if lead.size == 0:
        return False
    c = coeffs[lead[0]:]
    if c.size - 1 != z.size:
        return False
    return _backward_error(z, c) <= _BWD_TOL
