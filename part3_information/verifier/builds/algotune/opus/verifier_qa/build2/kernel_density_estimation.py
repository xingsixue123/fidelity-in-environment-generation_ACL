"""Validator for the kernel_density_estimation task.

Recomputes the reference log-density with sklearn KernelDensity (exactly as the task's solve does) and accepts
{'log_density': ...} of length num_query_points that is non-finite (e.g. -inf; None also counts) at exactly the
positions where the reference is non-finite, finite elsewhere, with |answer - ref| <= 1e-6 + 1e-4 |ref| there.
If the reference cannot be computed, every answer is rejected.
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

from numbers import Real as _Real

from sklearn.neighbors import KernelDensity as _KernelDensity

_KERNELS = ("gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine")


def _reference(problem):
    try:
        X = np.array(problem["data_points"], dtype=np.float64)
        Xq = np.array(problem["query_points"], dtype=np.float64)
        kernel = problem["kernel"]
        bandwidth = problem["bandwidth"]
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0:
            return None
        if Xq.shape[0] == 0:
            return np.zeros(0)
        if X.shape[1] != Xq.shape[1]:
            return None
        if not isinstance(bandwidth, _Real) or not bandwidth > 0:
            return None
        if kernel not in _KERNELS:
            return None
        kde = _KernelDensity(kernel=kernel, bandwidth=float(bandwidth))
        kde.fit(X)
        return np.asarray(kde.score_samples(Xq), dtype=np.float64)
    except Exception:
        return None


def _check(problem, solution):
    ref = _reference(problem)
    if ref is None or ref.ndim != 1:
        return False
    sol = _clean(solution, allow_none=True)
    ld = _get(sol, "log_density")
    if type(ld) is list:
        a = np.array([np.nan if v is None else v for v in ld])
    else:
        a = ld
    a = _real_array(a, shape=ref.shape, finite=False)
    bad_ref = ~np.isfinite(ref)
    bad_ans = ~np.isfinite(a)
    if not np.array_equal(bad_ref, bad_ans):
        return False
    ok = ~bad_ref
    return bool(np.all(np.abs(a[ok] - ref[ok]) <= 1e-6 + 1e-4 * np.abs(ref[ok])))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
