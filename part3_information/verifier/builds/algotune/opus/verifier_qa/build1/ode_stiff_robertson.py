"""Validator for the ode_stiff_robertson task.

The answer is the final state [y1, y2, y3] at t1 (list / tuple / 1-D numpy array of 3 finite reals). Two
references are computed: the task's Radau run (rtol 1e-11, atol 1e-9) and an independent BDF run (rtol 5e-10,
atol 1e-9); if either fails the answer is rejected. If the two references agree elementwise within
|bdf - radau| <= 5e-9 + 5e-6 |radau| the answer tolerance is rtol 3e-6, atol 3e-9, otherwise rtol 1e-5, atol 1e-8.
Accepted iff, for BOTH references and EVERY component (including the tiny y2),
|y - ref| <= atol + rtol |ref|; additionally every component must be >= -1e-10 and
|sum(y) - sum(y0)| <= 5e-6 (mass conservation).
"""
from scipy.integrate import solve_ivp as _solve_ivp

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


def _reference(problem, method, rtol, atol):
    y0 = np.array(problem['y0'], dtype=np.float64)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    k1, k2, k3 = (float(v) for v in problem['k'])

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3, k2 * y2 ** 2])

    sol = _solve_ivp(rober, [t0, t1], y0, method=method, rtol=rtol, atol=atol)
    if not sol.success:
        raise RuntimeError('reference failed')
    ref = np.asarray(sol.y[:, -1], dtype=np.float64)
    if ref.shape != (3,) or not np.all(np.isfinite(ref)):
        raise RuntimeError('reference not finite')
    return ref


def _check(problem, solution):
    y0 = np.array(problem['y0'], dtype=np.float64)
    if y0.shape != (3,):
        return False
    y = _as_real(solution, 1, shape=(3,))
    if y is None:
        return False
    if np.any(y < -1e-10):
        return False
    if abs(float(np.sum(y)) - float(np.sum(y0))) > 5e-6:
        return False
    try:
        ref_radau = _reference(problem, 'Radau', 1e-11, 1e-9)
        ref_bdf = _reference(problem, 'BDF', 5e-10, 1e-9)
    except Exception:
        return False
    if np.all(np.abs(ref_bdf - ref_radau) <= 5e-9 + 5e-6 * np.abs(ref_radau)):
        rtol, atol = 3e-6, 3e-9
    else:
        rtol, atol = 1e-5, 1e-8
    for ref in (ref_radau, ref_bdf):
        if not np.all(np.abs(y - ref) <= atol + rtol * np.abs(ref)):
            return False
    return True


def is_solution(problem, solution) -> bool:
    """True iff the final state matches both stiff references (Radau and BDF) componentwise."""
    return _run_guarded(_check, problem, solution)
