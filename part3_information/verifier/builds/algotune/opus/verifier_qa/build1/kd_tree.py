"""Validator for the kd_tree task.

The answer must be a dict with "indices" and "distances", both n_queries x k (k = min(problem k, n_points)).
indices: integers only (Python / numpy ints; integral floats and bools reject) in [0, n_points), no duplicate
within a row. distances: finite, non-negative, SQUARED Euclidean distances, ascending per row (a decrease of
more than 1e-5 rejects). Every returned distance must match (rtol = atol = 1e-4) both the squared distance from
the query to the returned point and the exact brute-force top-k squared distance at the same rank, so the
neighbours must be exact (100% recall); among neighbours tied at the same distance any index is accepted.
Plain (non-squared) Euclidean distances are rejected. Extra keys (e.g. boundary queries) are ignored.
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

_RTOL = 1e-4
_ATOL = 1e-4
_SORT_TOL = 1e-5
_CHUNK_ELEMS = 4_000_000


def _exact_topk(P, Q, k):
    """Exact k smallest squared distances (ascending) of every query, computed in float64."""
    nq = Q.shape[0]
    out = np.empty((nq, k))
    p2 = np.einsum('ij,ij->i', P, P)
    step = max(1, _CHUNK_ELEMS // max(1, P.shape[0]))
    for a in range(0, nq, step):
        Qc = Q[a:a + step]
        d2 = np.einsum('ij,ij->i', Qc, Qc)[:, None] + p2[None, :] - 2.0 * (Qc @ P.T)
        np.maximum(d2, 0.0, out=d2)
        if k < P.shape[0]:
            part = np.partition(d2, k - 1, axis=1)[:, :k]
        else:
            part = d2
        part.sort(axis=1)
        out[a:a + step] = part
    return out


def _check(problem, solution):
    P = np.array(problem['points'], dtype=np.float64)
    Q = np.array(problem['queries'], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1]:
        return False
    if not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
        return False
    k = problem['k']
    if type(k) not in _INT_TYPES or k < 0:
        return False
    k = min(int(k), P.shape[0])
    nq = Q.shape[0]
    if not _is_dict(solution):
        return False
    idx = _as_int(_get(solution, 'indices'), 2, shape=(nq, k)) if nq and k else None
    dist = _as_real(_get(solution, 'distances'), 2, shape=(nq, k)) if nq and k else None
    if nq == 0 or k == 0:
        ii, dd = _get(solution, 'indices'), _get(solution, 'distances')
        return _is_seq(ii) and _is_seq(dd) and len(ii) == len(dd) == nq and \
            all(_is_seq(r) and len(r) == 0 for r in ii) and all(_is_seq(r) and len(r) == 0 for r in dd)
    if idx is None or dist is None:
        return False
    if np.any(idx < 0) or np.any(idx >= P.shape[0]):
        return False
    if k > 1:
        srt = np.sort(idx, axis=1)
        if np.any(srt[:, 1:] == srt[:, :-1]):
            return False
        if np.any(np.diff(dist, axis=1) < -_SORT_TOL):
            return False
    if np.any(dist < 0):
        return False
    # distance of each returned point (direct difference, accurate)
    true_d = np.empty((nq, k))
    step = max(1, _CHUNK_ELEMS // max(1, k * P.shape[1]))
    for a in range(0, nq, step):
        diff = P[idx[a:a + step]] - Q[a:a + step, None, :]
        true_d[a:a + step] = np.einsum('ijk,ijk->ij', diff, diff)
    if np.any(np.abs(dist - true_d) > _ATOL + _RTOL * np.abs(true_d)):
        return False
    best = _exact_topk(P, Q, k)
    return bool(np.all(np.abs(dist - best) <= _ATOL + _RTOL * np.abs(best)))


def is_solution(problem, solution) -> bool:
    """True iff indices/distances are the exact k nearest neighbours with squared distances, sorted ascending."""
    return _run_guarded(_check, problem, solution)
