"""Validator for lasso.

The answer is w (d floats). It is accepted iff it is a finite real vector of length d whose Lasso objective
    f(w) = ||y - X w||^2 / (2 n) + 0.1 * ||w||_1
is within relative 1e-6 of the optimum f* = f(w_tight), w_tight = sklearn Lasso solved to tol=1e-12 (if that solve
hits its iteration limit, f* = min(f(w_tight), f(w_ref)) with w_ref the reference solution, sklearn Lasso with default
tol). The objective is the description's definition of a solution; the Lasso optimum is unique for these random X,
but coefficient-wise comparison would be fragile (the reference's coefficients are off by up to ~4e-4). The
reference itself is ~1e-8 suboptimal;
multiplying the optimal w by 1.01 costs ~5e-4, adding 1e-6 noise to every coefficient costs ~1e-5.
"""
import math
import numbers
import warnings

import numpy as np
from sklearn import linear_model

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


_ALPHA = 0.1
_RTOL = 1e-6


def _objective(X, y, w):
    r = y - X @ w
    return float(r @ r) / (2.0 * X.shape[0]) + _ALPHA * float(np.abs(w).sum())


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64).ravel()
    if X.ndim != 2 or X.shape[0] != y.size or X.shape[0] == 0:
        return False
    d = X.shape[1]
    if isinstance(solution, dict):
        return False
    w = _as_real_array(solution)
    if w is None or w.size != d or w.ndim not in (1, 2) or (w.ndim == 2 and 1 not in w.shape):
        return False
    w = w.ravel()

    fw = _objective(X, y, w)
    m = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False, tol=1e-12, max_iter=100000).fit(X, y)
    fstar = _objective(X, y, np.asarray(m.coef_, dtype=np.float64))
    if not (m.n_iter_ < 100000) or not math.isfinite(fstar):
        # tight solve did not converge: also use the reference's own solution
        ref = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False).fit(X, y)
        f_ref = _objective(X, y, np.asarray(ref.coef_, dtype=np.float64))
        fstar = min(fstar, f_ref) if math.isfinite(fstar) else f_ref
    return fw <= fstar + _RTOL * max(abs(fstar), 1e-12)
