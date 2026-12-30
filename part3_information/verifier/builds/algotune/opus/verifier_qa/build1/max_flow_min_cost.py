"""Validator for the max_flow_min_cost task.

The answer is an n x n flow matrix (nested list / numpy array of finite reals; real-valued flows are accepted).
With absolute tolerance 1e-5 it must satisfy: non-negativity, capacity (F[i][j] <= capacity[i][j] + 1e-5, so
flow on non-edges is ~0), no flow in both directions of a pair, no self-loop flow, conservation at every node
other than s and t, source/sink balance (net out of s equals net into t), total flow >= reference max flow -
1e-5 and cost sum(cost * F) <= reference cost + 1e-5.

The reference is the task's own solve, recomputed literally: networkx Graph with edge attributes 'capacity' and
'cost' and nx.max_flow_min_cost(G, s, t). Note that networkx reads edge costs from the attribute 'weight', so that
reference ignores the cost matrix: its flow is a maximum flow but not necessarily a cheapest one. The bar is the
cost (under the problem's cost matrix) of that reference flow; every true min-cost maximum flow is therefore
accepted, and the reference's own output is accepted too.
"""
import networkx as _nx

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

_TOL = 1e-5


def _reference(problem, n):
    """The task's solve: returns the reference flow matrix (networkx, attribute names as in the task)."""
    capacity, cost = problem['capacity'], problem['cost']
    s_idx, t_idx = problem['s'], problem['t']
    G = _nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if capacity[i][j] > 0:
                G.add_edge(i, j, capacity=capacity[i][j], cost=cost[i][j])
    flow = _nx.max_flow_min_cost(G, s_idx, t_idx)
    R = np.zeros((n, n))
    for i, row in flow.items():
        for j, f in row.items():
            R[i, j] = f
    return R


def _check(problem, solution):
    cap = np.array(problem['capacity'], dtype=np.float64)
    cost = np.array(problem['cost'], dtype=np.float64)
    s, t = problem['s'], problem['t']
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if type(s) not in _INT_TYPES or type(t) not in _INT_TYPES or not (0 <= s < n and 0 <= t < n):
        return False
    s, t = int(s), int(t)
    F = _as_real(solution, 2, shape=(n, n))
    if F is None:
        return False
    if np.any(F < -_TOL) or np.any(F > cap + _TOL):
        return False
    if np.any(np.abs(np.diag(F)) > _TOL):
        return False
    if np.any((F > _TOL) & (F.T > _TOL)):
        return False
    net_out = F.sum(axis=1) - F.sum(axis=0)
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net_out[mask]) > _TOL):
        return False
    value = float(net_out[s])
    if s != t and abs(value + float(net_out[t])) > _TOL:
        return False
    total_cost = float(np.sum(cost * F))
    try:
        R = _reference(problem, n)
    except Exception:
        return False
    net_ref = R.sum(axis=1) - R.sum(axis=0)
    ref_value = float(net_ref[s])
    ref_cost = float(np.sum(cost * R))
    if not (_math.isfinite(ref_value) and _math.isfinite(ref_cost)):
        return False
    if value < ref_value - _TOL:
        return False
    return total_cost <= ref_cost + _TOL


def is_solution(problem, solution) -> bool:
    """True iff solution is a feasible maximum s-t flow whose cost is minimal (all within 1e-5)."""
    return _run_guarded(_check, problem, solution)
