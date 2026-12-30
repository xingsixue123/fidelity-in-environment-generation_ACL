"""Validator for the psd_cone_projection task.

The answer must be {"X": X} with X a finite real n x n matrix (a complex X, as np.linalg.eig-based code may
produce, is taken by its real part when every imaginary part is <= 1e-9 * max(1, max|Re X|)). Accepted iff
  * X is symmetric: |X - X^T| <= 1e-8 + 1e-5 |X^T| elementwise,
  * every eigenvalue of (X + X^T)/2 is >= -1e-5,
  * the objective ||A - X||_F^2 is within rtol 1e-5 of the optimal value
    ||A - A_s||_F^2 + sum_i min(lambda_i(A_s), 0)^2 (A_s = (A + A^T)/2), i.e.
    |obj - obj*| <= 1e-5 obj* + 1e-12 max(1, ||A||_F^2).
"""
from numpy.linalg import eigvalsh as _eigvalsh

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

_OBJ_RTOL = 1e-5
_EIG_TOL = 1e-5


def _check(problem, solution):
    A = np.array(problem['A'], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not _is_dict(solution):
        return False
    Xin = _get(solution, 'X')
    X = _as_real(Xin, 2, shape=(n, n))
    if X is None:
        # complex output (e.g. from np.linalg.eig) is accepted when its imaginary part is negligible
        Xc = _as_array(Xin, 2, _REAL_TYPES | _COMPLEX_TYPES, np.complex128, (n, n))
        if Xc is None or not np.all(np.isfinite(Xc)):
            return False
        if float(np.max(np.abs(Xc.imag))) > 1e-9 * max(1.0, float(np.max(np.abs(Xc.real)))):
            return False
        X = np.ascontiguousarray(Xc.real)
    if n == 0:
        return True
    if np.any(np.abs(X - X.T) > 1e-8 + 1e-5 * np.abs(X.T)):
        return False
    Xs = 0.5 * (X + X.T)
    if float(np.min(_eigvalsh(Xs))) < -_EIG_TOL:
        return False
    As = 0.5 * (A + A.T)
    lam = _eigvalsh(As)
    obj_ref = float(np.sum((A - As) ** 2) + np.sum(np.minimum(lam, 0.0) ** 2))
    obj = float(np.sum((A - X) ** 2))
    atol = 1e-12 * max(1.0, float(np.sum(A * A)))
    return abs(obj - obj_ref) <= _OBJ_RTOL * obj_ref + atol


def is_solution(problem, solution) -> bool:
    """True iff solution['X'] is (numerically) the projection of A onto the PSD cone."""
    return _run_guarded(_check, problem, solution)
