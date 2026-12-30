"""Validator for the randomized_svd task.

The answer must be a dict with finite real arrays U (n x k), S (k,), V (m x k), k = n_components. Accepted iff
  * U and V have orthonormal columns: every entry of U^T U - I and V^T V - I within 1e-5 of zero,
  * S is non-negative and non-increasing (any increase rejects; ties are fine),
  * ||A - U diag(S) V^T||_F / max(1, ||A||_F) <= tol, where
    tol = min(0.9, 0.5 * f * (1 + max(n, m)/2000) * (1 + 2 (1 - k/min(n, m)))),
    f = 2 (ill_conditioned), 1.5 (sparse), 0.8 (low_rank), 1 otherwise.
Singular values are not compared with a reference.
"""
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

_ORTH_TOL = 1e-5
_TYPE_FACTOR = {'ill_conditioned': 2.0, 'sparse': 1.5, 'low_rank': 0.8}


def _check(problem, solution):
    A = np.array(problem['matrix'], dtype=np.float64)
    if A.ndim != 2 or not np.all(np.isfinite(A)):
        return False
    n, m = A.shape
    k = problem['n_components']
    if type(k) not in _INT_TYPES or k < 1 or k > min(n, m):
        return False
    k = int(k)
    if not _is_dict(solution):
        return False
    U = _as_real(_get(solution, 'U'), 2, shape=(n, k))
    S = _as_real(_get(solution, 'S'), 1, shape=(k,))
    V = _as_real(_get(solution, 'V'), 2, shape=(m, k))
    if U is None or S is None or V is None:
        return False
    if np.any(S < 0) or np.any(np.diff(S) > 0):
        return False
    I = np.eye(k)
    GU = U.T @ U
    GV = V.T @ V
    if np.any(np.abs(GU - I) > _ORTH_TOL) or np.any(np.abs(GV - I) > _ORTH_TOL):
        return False
    # ||A - U S V^T||^2 = ||A||^2 - 2 sum_i S_i u_i^T A v_i + sum_ij S_i S_j (U^T U)_ij (V^T V)_ij
    normA2 = float(np.sum(A * A))
    cross = float(np.sum(S * np.einsum('ij,ij->j', U, A @ V)))
    recon = float(S @ (GU * GV) @ S)
    err2 = max(normA2 - 2.0 * cross + recon, 0.0)
    rel = _math.sqrt(err2) / max(1.0, _math.sqrt(normA2))
    f = _TYPE_FACTOR.get(problem.get('matrix_type'), 1.0)
    tol = 0.5 * f * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / min(n, m)))
    tol = min(tol, 0.9)
    return rel <= tol


def is_solution(problem, solution) -> bool:
    """True iff U, S, V form a rank-k SVD-like approximation of A of the required (loose) quality."""
    return _run_guarded(_check, problem, solution)
