"""Validator for the minimum_volume_ellipsoid task.

Accepts {'objective_value': float, 'ellipsoid': {'X': d x d, 'Y': d}} with finite entries, X symmetric
(rtol 1e-5, atol 1e-8) with eigenvalues >= -1e-8 and det X > 0, every point inside: ||X a_i + Y||_2 <= 1 + 1e-8,
objective_value equal to -log det X within rtol 1e-5 / atol 1e-8, and objective_value within 1% of the CLARABEL
reference optimum (|obj - ref| <= 0.01 |ref| + 1e-8).  If the reference cannot be solved the answer is rejected.
"""

# ----------------------------------------------------------------------------------------------------------------
# Shared input-sanitising helpers (the same block is copied into every validator file so each file is standalone).
#
# Solutions are read only through C-level base-class methods (list.__iter__, dict.items, ndarray.view, ...) and
# turned into plain lists / dicts / numeric numpy arrays / Python scalars.  Generators, custom objects, lazy wrappers
# and anything else that could run solver-defined code inside the validator are rejected.
# ----------------------------------------------------------------------------------------------------------------
import math
import warnings

import numpy as np


class _Reject(Exception):
    """Internal: the solution is malformed or wrong; is_solution returns False."""


def _numpy_scalar_types():
    out = set()
    for t in set(np.sctypeDict.values()):
        try:
            if issubclass(t, (np.bool_, np.integer, np.floating, np.complexfloating)):
                out.add(t)
        except TypeError:
            pass
    return frozenset(out)


_NP_SCALARS = _numpy_scalar_types()
_PY_SCALARS = frozenset((bool, int, float, complex))
_NONE_T = type(None)
_MAX_DEPTH = 8


def _np_scalar(x):
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return complex(x)


def _clean(x, allow_str=False, allow_none=False, depth=0):
    """Plain, fully materialised copy of x (see module comment); raises _Reject on anything unexpected."""
    if depth > _MAX_DEPTH:
        raise _Reject("nesting too deep")
    t = type(x)
    if t in _PY_SCALARS:
        return x
    if t in _NP_SCALARS:
        return _np_scalar(x)
    if t is _NONE_T:
        if allow_none:
            return None
        raise _Reject("None")
    if t is str:
        if allow_str:
            return x
        raise _Reject("str")
    if issubclass(t, np.ndarray):
        a = np.ndarray.view(x, np.ndarray)
        kind = a.dtype.kind
        if kind in "biufc":
            return np.array(a, copy=True)
        if kind == "O" or (kind == "U" and allow_str):
            return _clean(np.ndarray.tolist(a), allow_str, allow_none, depth + 1)
        raise _Reject("unsupported array dtype")
    if issubclass(t, list) or issubclass(t, tuple):
        items = list(list.__iter__(x)) if issubclass(t, list) else list(tuple.__iter__(x))
        ok = _PY_SCALARS
        if allow_none:
            ok = ok | {_NONE_T}
        if allow_str:
            ok = ok | {str}
        if set(map(type, items)) <= ok:
            return items
        return [_clean(v, allow_str, allow_none, depth + 1) for v in items]
    if issubclass(t, dict):
        out = {}
        for k, v in dict.items(x):
            if type(k) is not str:
                raise _Reject("non-str key")
            out[k] = _clean(v, allow_str, allow_none, depth + 1)
        return out
    raise _Reject("unsupported type %r" % (t,))


def _get(d, key):
    """d[key] for a cleaned dict; missing key / non-dict raises _Reject."""
    if type(d) is not dict or key not in d:
        raise _Reject("missing key %r" % (key,))
    return d[key]


def _has_bool(x):
    t = type(x)
    if t is bool:
        return True
    if t is list:
        types = set(map(type, x))
        if bool in types:
            return True
        return any(_has_bool(v) for v in x if type(v) is list or type(v) is np.ndarray)
    if t is np.ndarray:
        return x.dtype.kind == "b"
    return False


def _real_array(x, shape=None, finite=True, imag_tol=1e-9):
    """Cleaned structure -> float64 ndarray (bools allowed as 0/1, complex only with negligible imaginary part)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = np.array(x)
    kind = a.dtype.kind
    if kind == "c":
        re, im = a.real, a.imag
        scale = max(1.0, float(np.max(np.abs(re)))) if re.size and np.all(np.isfinite(re)) else 1.0
        if im.size and not np.all(np.abs(im) <= imag_tol * scale):
            raise _Reject("complex values")
        a = re
        kind = a.dtype.kind
    if kind not in "biuf":
        raise _Reject("non-numeric values")
    a = a.astype(np.float64)
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    if finite and not np.all(np.isfinite(a)):
        raise _Reject("non-finite values")
    return a


def _int_array(x, shape=None, allow_float=False):
    """Cleaned structure -> int64 ndarray. Bools are rejected; integral floats only if allow_float."""
    if _has_bool(x):
        raise _Reject("bool used as integer")
    a = np.array(x)
    kind = a.dtype.kind
    if a.size == 0 and kind == "f":
        a = a.astype(np.int64)
        kind = "i"
    if kind == "f":
        if not allow_float:
            raise _Reject("float used as integer")
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or (a.size and np.max(np.abs(a)) > 2.0 ** 62):
            raise _Reject("non-integral value")
        a = a.astype(np.int64)
    elif kind == "u":
        if a.size and np.max(a) > 2 ** 62:
            raise _Reject("integer too large")
        a = a.astype(np.int64)
    elif kind == "i":
        a = a.astype(np.int64)
    else:
        raise _Reject("non-integer values")
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    return a
# ---------------------------------------------- end of shared helpers ----------------------------------------------

import cvxpy as _cp


def _ref_vectorized(points):
    n, d = points.shape
    X = _cp.Variable((d, d), symmetric=True)
    Y = _cp.Variable((d,))
    expr = points @ X + np.ones((n, 1)) @ _cp.reshape(Y, (1, d))
    prob = _cp.Problem(_cp.Minimize(-_cp.log_det(X)), [_cp.SOC(np.ones(n), expr, axis=1)])
    prob.solve(solver=_cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate"):
        return None
    return float(prob.value)


def _ref_loop(points):
    n, d = points.shape
    X = _cp.Variable((d, d), symmetric=True)
    Y = _cp.Variable((d,))
    cons = [_cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = _cp.Problem(_cp.Minimize(-_cp.log_det(X)), cons)
    prob.solve(solver=_cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate"):
        return None
    return float(prob.value)


def _reference(points):
    for f in (_ref_vectorized, _ref_loop):
        try:
            v = f(points)
            if v is not None and math.isfinite(v):
                return v
        except Exception:
            pass
    return None


def _check(problem, solution):
    pts = np.array(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[0] == 0 or pts.shape[1] == 0 or not np.all(np.isfinite(pts)):
        return False
    n, d = pts.shape
    sol = _clean(solution)
    obj = float(_real_array(_get(sol, "objective_value"), shape=()))
    ell = _get(sol, "ellipsoid")
    X = _real_array(_get(ell, "X"), shape=(d, d))
    Y = _real_array(_get(ell, "Y"), shape=(d,))

    if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
        return False
    if not np.min(np.linalg.eigvalsh((X + X.T) / 2.0)) >= -1e-8:
        return False
    sign, logdet = np.linalg.slogdet(X)
    if not (sign > 0 and math.isfinite(logdet)):
        return False
    f_X = -float(logdet)
    if not abs(obj - f_X) <= 1e-8 + 1e-5 * abs(f_X):
        return False
    radii = np.linalg.norm(pts @ X.T + Y[None, :], axis=1)
    if not np.all(radii <= 1.0 + 1e-8):
        return False

    ref = _reference(pts)
    if ref is None:
        return False
    return bool(abs(obj - ref) <= 0.01 * abs(ref) + 1e-8)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
