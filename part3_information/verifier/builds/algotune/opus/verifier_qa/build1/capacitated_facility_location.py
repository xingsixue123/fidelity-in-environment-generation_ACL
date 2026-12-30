"""Validator for the capacitated_facility_location task.

The answer must be a dict with keys "objective_value" (must be present; its value is ignored), "facility_status"
(n entries: bools, or numbers cast to bool - any nonzero means open) and "assignments" (n x m finite numbers,
rounded to the nearest integer, which must be 0 or 1). On the rounded assignments: every customer is assigned
to exactly one facility, only open facilities serve customers, and each facility's served demand is at most its
capacity (+ 1e-6 * max(1, capacity)). The cost is recomputed from facility_status and the rounded assignments.
The reference is the HiGHS MIP optimum of the task's model (solved with highspy directly, default MIP settings,
the answer given as a start solution). Accepted iff cost <= 1.01 * reference + 1e-6 (no lower bound). If HiGHS
cannot solve the model to optimality (900 s limit), the answer is accepted only when the proven dual bound
already certifies cost <= 1.01 * bound + 1e-6; otherwise it is rejected.
"""
import highspy as _highspy
import scipy.sparse as _sp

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

_GAP_FACTOR = 1.01
_TIME_LIMIT = 900.0


def _solve_mip(f, s, d, c, start=None):
    """min f.y + sum c*x s.t. sum_i x_ij = 1, d.x_i <= s_i y_i, x_ij <= y_i, binary. Returns (status, obj, bound)."""
    nf, nc = f.size, d.size
    nv = nf + nf * nc                                         # y_i, then x_ij at nf + i*nc + j
    xi = np.repeat(np.arange(nf), nc)
    xj = np.tile(np.arange(nc), nf)
    xcol = nf + xi * nc + xj
    nl = nf * nc
    r_assign = xj                                             # rows 0..nc-1
    r_cap = nc + np.arange(nf)                                # rows nc..nc+nf-1
    r_link = nc + nf + np.arange(nl)                          # rows nc+nf..
    rows = np.concatenate([r_assign, nc + xi, r_cap, r_link, r_link])
    cols = np.concatenate([xcol, xcol, np.arange(nf), xcol, xi])
    vals = np.concatenate([np.ones(nl), d[xj], -s, np.ones(nl), -np.ones(nl)])
    nrow = nc + nf + nl
    A = _sp.csc_matrix((vals, (rows, cols)), shape=(nrow, nv))
    inf = _highspy.kHighsInf
    lo = np.concatenate([np.ones(nc), np.full(nf + nl, -inf)])
    hi = np.concatenate([np.ones(nc), np.zeros(nf + nl)])
    h = _highspy.Highs()
    h.setOptionValue('output_flag', False)
    h.setOptionValue('time_limit', _TIME_LIMIT)
    lp = _highspy.HighsLp()
    lp.num_col_ = nv
    lp.num_row_ = nrow
    lp.col_cost_ = np.concatenate([f, c.ravel()])
    lp.col_lower_ = np.zeros(nv)
    lp.col_upper_ = np.ones(nv)
    lp.row_lower_ = lo
    lp.row_upper_ = hi
    lp.a_matrix_.format_ = _highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = A.indptr
    lp.a_matrix_.index_ = A.indices
    lp.a_matrix_.value_ = A.data
    lp.a_matrix_.num_col_ = nv
    lp.a_matrix_.num_row_ = nrow
    lp.integrality_ = [_highspy.HighsVarType.kInteger] * nv
    h.passModel(lp)
    if start is not None:
        try:
            sol = _highspy.HighsSolution()
            sol.col_value = [float(v) for v in start]
            h.setSolution(sol)
        except Exception:
            pass
    h.run()
    status = h.getModelStatus()
    info = h.getInfo()
    return status, float(info.objective_function_value), float(info.mip_dual_bound)


def _check(problem, solution):
    f = np.array(problem['fixed_costs'], dtype=np.float64)
    s = np.array(problem['capacities'], dtype=np.float64)
    d = np.array(problem['demands'], dtype=np.float64)
    c = np.array(problem['transportation_costs'], dtype=np.float64)
    nf, nc = f.size, d.size
    if f.ndim != 1 or s.shape != (nf,) or d.ndim != 1 or c.shape != (nf, nc):
        return False
    if not all(np.all(np.isfinite(a)) for a in (f, s, d, c)):
        return False
    if not _is_dict(solution) or _get(solution, 'objective_value') is _MISSING:
        return False
    y = _as_real(_get(solution, 'facility_status'), 1, shape=(nf,), allow_bool=True)
    X = _as_real(_get(solution, 'assignments'), 2, shape=(nf, nc), allow_bool=True)
    if y is None or X is None:
        return False
    y = (y != 0).astype(np.float64)
    X = np.round(X)
    if np.any((X != 0.0) & (X != 1.0)):
        return False
    if np.any(X.sum(axis=0) != 1.0):
        return False
    if np.any(X > y[:, None]):
        return False
    if np.any(X @ d > s * y + 1e-6 * np.maximum(1.0, np.abs(s))):
        return False
    cost = float(f @ y + np.sum(c * X))
    if nf == 0 or nc == 0:
        return True
    start = np.concatenate([y, X.ravel()])
    try:
        status, obj, bound = _solve_mip(f, s, d, c, start)
    except Exception:
        return False
    if status == _highspy.HighsModelStatus.kOptimal and _math.isfinite(obj):
        return cost <= _GAP_FACTOR * obj + 1e-6
    if _math.isfinite(bound):
        return cost <= _GAP_FACTOR * bound + 1e-6
    return False


def is_solution(problem, solution) -> bool:
    """True iff the assignment is feasible and its cost is within 1% of the HiGHS MIP optimum."""
    return _run_guarded(_check, problem, solution)
