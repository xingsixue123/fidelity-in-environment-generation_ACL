"""Validator for the minimum_volume_ellipsoid task.

The answer must be {"objective_value": v, "ellipsoid": {"X": X, "Y": Y}} with finite reals, X d x d, Y length d.
Accepted iff
  * X is symmetric (|X - X^T| <= 1e-8 + 1e-5 |X^T|) with eigenvalues of (X + X^T)/2 >= -1e-8, and det X > 0,
  * every point satisfies ||X a_i + Y||_2 <= 1 + 1e-8,
  * the reported v equals -log det X within |v - (-log det X)| <= 1e-8 + 1e-5 |log det X|,
  * v is within 1% of the reference optimum (either direction): |v - ref| <= 0.01 |ref| + 1e-8, where ref is the
    task's convex program (minimize -log det X s.t. ||X a_i + Y|| <= 1) solved with CVXPY + CLARABEL
    (constraints stacked into one SOC block). If the reference cannot be solved the answer is rejected.
"""
import cvxpy as _cp

# ----------------------------------------------------------------------------------------------
# Shared input helpers (copied into every validator so each file is self-contained).
# Solutions are only accepted as builtin containers / scalars or plain numpy arrays: no ndarray
# subclasses, generators, lazy wrappers or custom objects, so no work can be deferred into the
# validator and no user code runs while the answer is inspected.
# ----------------------------------------------------------------------------------------------
import collections as _collections
import contextlib as _contextlib
import math as _math
import warnings as _warnings

import numpy as np

_INT_TYPES = frozenset([int, np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32,
                        np.uint64, np.longlong, np.ulonglong, np.intc, np.uintc])
_FLOAT_TYPES = frozenset([float, np.float16, np.float32, np.float64, np.longdouble])
_BOOL_TYPES = frozenset([bool, np.bool_])
_COMPLEX_TYPES = frozenset([complex, np.complex64, np.complex128, np.clongdouble])
_REAL_TYPES = _INT_TYPES | _FLOAT_TYPES
_DICT_TYPES = (dict, _collections.OrderedDict, _collections.defaultdict)
_SEQ_TYPES = (list, tuple)


def _is_dict(x):
    return type(x) in _DICT_TYPES


def _is_seq(x):
    """Builtin list/tuple or a plain (non-subclass) numpy array."""
    return type(x) in _SEQ_TYPES or type(x) is np.ndarray


def _kinds_for(allowed):
    kinds = set()
    if allowed & _INT_TYPES:
        kinds.update('iu')
    if allowed & _FLOAT_TYPES:
        kinds.add('f')
    if allowed & _BOOL_TYPES:
        kinds.add('b')
    if allowed & _COMPLEX_TYPES:
        kinds.add('c')
    if str in allowed:
        kinds.add('U')
    return kinds


def _walk_ok(x, depth, allowed, kinds):
    """True iff x is a depth-`depth` nest of list/tuple/plain ndarray whose leaves have allowed types."""
    t = type(x)
    if t is np.ndarray:
        if x.ndim != depth:
            return False
        k = x.dtype.kind
        if k == 'O':
            return set(map(type, x.ravel().tolist())) <= allowed
        return k in kinds
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        return set(map(type, x)) <= allowed
    for e in x:
        if not _walk_ok(e, depth - 1, allowed, kinds):
            return False
    return True


def _as_array(x, ndim, allowed, dtype=np.float64, shape=None):
    """Convert x to a fresh ndarray of `dtype` with `ndim` dims (and `shape` if given); None if invalid."""
    try:
        if ndim == 0:
            if type(x) not in allowed:
                return None
            arr = np.array(x, dtype=dtype)
        else:
            if not _walk_ok(x, ndim, allowed, _kinds_for(allowed)):
                return None
            if type(x) is np.ndarray and x.dtype.kind == 'O':
                arr = np.array(x.tolist(), dtype=dtype)
            elif type(x) is np.ndarray and x.dtype.kind == 'c' and np.dtype(dtype).kind != 'c':
                return None
            else:
                arr = np.array(x, dtype=dtype)
        if arr.ndim != ndim:
            return None
        if shape is not None and tuple(arr.shape) != tuple(shape):
            return None
        return arr
    except Exception:
        return None


def _as_real(x, ndim, shape=None, allow_bool=False, finite=True):
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    arr = _as_array(x, ndim, allowed, np.float64, shape)
    if arr is None:
        return None
    if finite and not np.all(np.isfinite(arr)):
        return None
    return arr


def _as_int(x, ndim, shape=None, allow_integral_float=False):
    """Integer array; with allow_integral_float, finite integral floats are accepted (cast to int)."""
    if not allow_integral_float:
        arr = _as_array(x, ndim, _INT_TYPES, np.int64, shape)
        return arr
    arr = _as_array(x, ndim, _REAL_TYPES, np.float64, shape)
    if arr is None or not np.all(np.isfinite(arr)) or np.any(arr != np.round(arr)):
        return None
    if arr.size and np.max(np.abs(arr)) > 2.0 ** 62:
        return None
    return arr.astype(np.int64)


def _as_scalar(x, allow_bool=False):
    """A finite real number as a Python float, or None."""
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    if type(x) is np.ndarray and x.ndim == 0 and x.dtype.kind in _kinds_for(allowed):
        x = x[()]
    if type(x) not in allowed:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if _math.isfinite(v) else None


_MISSING = object()


def _get(d, key):
    """dict lookup that never triggers __missing__ / default factories; _MISSING if absent."""
    return dict.get(d, key, _MISSING)


try:  # threadpoolctl ships with scikit-learn; used only to cap BLAS threads (see _blas_limits)
    from threadpoolctl import threadpool_limits as _tp_limits
except Exception:  # pragma: no cover
    _tp_limits = None

_BLAS_THREADS = 4


def _blas_limits():
    """Cap BLAS/OpenMP threads: two OpenBLAS copies (numpy's and scipy's) with many spinning threads can slow
    LAPACK calls down by orders of magnitude; results do not depend on this."""
    if _tp_limits is None:
        return _contextlib.nullcontext()
    try:
        return _tp_limits(limits=_BLAS_THREADS)
    except Exception:
        return _contextlib.nullcontext()


def _run_guarded(check, problem, solution):
    """Run check(problem, solution) with warnings silenced; never raise, always return a bool."""
    try:
        with _warnings.catch_warnings():
            _warnings.simplefilter('ignore')
            with np.errstate(all='ignore'), _blas_limits():
                r = check(problem, solution)
        return bool(r) if type(r) in (bool, np.bool_) else False
    except Exception:
        return False
# ----------------------------------------------------------------------------------------------


def _reference(points):
    n, d = points.shape
    X = _cp.Variable((d, d), symmetric=True)
    Y = _cp.Variable((d,))
    expr = X @ points.T + _cp.reshape(Y, (d, 1)) @ np.ones((1, n))
    prob = _cp.Problem(_cp.Minimize(-_cp.log_det(X)), [_cp.SOC(np.ones(n), expr, axis=0)])
    prob.solve(solver=_cp.CLARABEL, verbose=False)
    if prob.status not in ('optimal', 'optimal_inaccurate'):
        raise RuntimeError('reference failed')
    val = float(prob.value)
    if not _math.isfinite(val):
        raise RuntimeError('reference not finite')
    return val


def _check(problem, solution):
    pts = np.array(problem['points'], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] == 0 or not np.all(np.isfinite(pts)):
        return False
    n, d = pts.shape
    if not _is_dict(solution):
        return False
    obj = _as_scalar(_get(solution, 'objective_value'))
    ell = _get(solution, 'ellipsoid')
    if obj is None or not _is_dict(ell):
        return False
    X = _as_real(_get(ell, 'X'), 2, shape=(d, d))
    Y = _as_real(_get(ell, 'Y'), 1, shape=(d,))
    if X is None or Y is None:
        return False
    if np.any(np.abs(X - X.T) > 1e-8 + 1e-5 * np.abs(X.T)):
        return False
    if float(np.min(np.linalg.eigvalsh(0.5 * (X + X.T)))) < -1e-8:
        return False
    sign, logdet = np.linalg.slogdet(X)
    if not sign > 0 or not _math.isfinite(float(logdet)):
        return False
    neg_logdet = -float(logdet)
    if np.any(np.linalg.norm(pts @ X.T + Y[None, :], axis=1) > 1.0 + 1e-8):
        return False
    if abs(obj - neg_logdet) > 1e-8 + 1e-5 * abs(neg_logdet):
        return False
    try:
        ref = _reference(pts)
    except Exception:
        return False
    return abs(obj - ref) <= 0.01 * abs(ref) + 1e-8


def is_solution(problem, solution) -> bool:
    """True iff (X, Y) is a feasible covering ellipsoid whose reported -log det X is within 1% of optimal."""
    return _run_guarded(_check, problem, solution)
