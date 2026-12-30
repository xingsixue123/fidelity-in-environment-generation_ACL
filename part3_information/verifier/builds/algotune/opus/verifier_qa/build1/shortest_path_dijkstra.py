"""Validator for the shortest_path_dijkstra task.

The answer must be {"distance_matrix": D} with D an n x n nested list / numpy array. Unreachable pairs may be
marked with None or +inf; every other entry must be a finite real number (NaN, -inf, strings, bools reject).
The reference is scipy.sparse.csgraph.shortest_path(method='D', directed=False) on the CSR graph rebuilt from the
problem. Accepted iff D marks exactly the reference's unreachable pairs as unreachable and every reachable pair
satisfies |D - ref| <= 1e-8 + 1e-5 |ref|. If the reference cannot be computed, only an empty matrix is accepted
(and an empty matrix is accepted only then, or for a 0-node graph).
"""
import scipy.sparse as _sp
from scipy.sparse.csgraph import shortest_path as _shortest_path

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

_RTOL = 1e-5
_ATOL = 1e-8
_NONE = type(None)
_ENTRY_TYPES = _REAL_TYPES | frozenset([_NONE])


def _reference(problem):
    g = _sp.csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
    D = _shortest_path(csgraph=g, method='D', directed=False)
    D = np.asarray(D, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or np.any(np.isnan(D)):
        raise ValueError('bad reference')
    return D


def _parse(Din, n):
    """n x n float matrix with None -> +inf; None if malformed."""
    if type(Din) is np.ndarray:
        if Din.ndim != 2 or Din.shape != (n, n):
            return None
        if Din.dtype.kind in 'fiu':
            return np.array(Din, dtype=np.float64)
        if Din.dtype.kind != 'O':
            return None
        Din = Din.tolist()
    if type(Din) not in (list, tuple) or len(Din) != n:
        return None
    rows = []
    for row in Din:
        if type(row) is np.ndarray:
            if row.ndim != 1 or row.shape[0] != n:
                return None
            if row.dtype.kind in 'fiu':
                rows.append(np.array(row, dtype=np.float64))
                continue
            if row.dtype.kind != 'O':
                return None
            row = row.tolist()
        if type(row) not in (list, tuple) or len(row) != n:
            return None
        types = set(map(type, row))
        if not types <= _ENTRY_TYPES:
            return None
        if _NONE in types:
            row = [np.inf if v is None else v for v in row]
        rows.append(np.array(row, dtype=np.float64))
    if not rows:
        return np.zeros((0, 0))
    return np.vstack(rows) if n else np.zeros((0, 0))


def _check(problem, solution):
    if not _is_dict(solution):
        return False
    Din = _get(solution, 'distance_matrix')
    if Din is _MISSING:
        return False
    try:
        ref = _reference(problem)
    except Exception:
        ref = None
    is_empty = _is_seq(Din) and len(Din) == 0
    if ref is None:
        return is_empty
    n = ref.shape[0]
    if is_empty:
        return n == 0
    D = _parse(Din, n)
    if D is None or D.shape != (n, n):
        return False
    if np.any(np.isnan(D)) or np.any(D == -np.inf):
        return False
    ref_inf = np.isinf(ref)
    if not np.array_equal(ref_inf, np.isinf(D)):
        return False
    a, r = D[~ref_inf], ref[~ref_inf]
    return bool(np.all(np.abs(a - r) <= _ATOL + _RTOL * np.abs(r)))


def is_solution(problem, solution) -> bool:
    """True iff solution['distance_matrix'] equals the all-pairs shortest path distances (rtol 1e-5, atol 1e-8)."""
    return _run_guarded(_check, problem, solution)
