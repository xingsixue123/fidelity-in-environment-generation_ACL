"""Validator for the tsp task.

The answer is a list / tuple / 1-D integer numpy array with exactly n + 1 entries (integers only: integral floats
and bools reject), starting and ending at city 0 (closing repeat required) and visiting every other city exactly
once. Every traversed distance must be positive (n = 1: only [0, 0] is accepted) and the tour cost must not
exceed the optimum. The optimum is obtained with OR-Tools CP-SAT (AddCircuit model as in the task, the answer as a
hint, 8 workers): the answer is accepted iff CP-SAT proves that no tour is cheaper than it (OPTIMAL with value
>= cost, or a proven bound >= cost when the 900 s limit is hit). If CP-SAT finds a cheaper tour, or can
decide neither way, the answer is rejected. Non-integral distance matrices are scaled by 1e6 and rounded.
"""
from ortools.sat.python import cp_model as _cp_model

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

_TIME_LIMIT = 900.0


def _optimum_check(D, tour_cost, tour):
    """True iff CP-SAT proves there is no tour with cost < tour_cost (D integral)."""
    n = D.shape[0]
    model = _cp_model.CpModel()
    arcs = []
    x = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                v = model.NewBoolVar('')
                x[i, j] = v
                arcs.append((i, j, v))
    model.AddCircuit(arcs)
    model.Minimize(sum(int(D[i, j]) * v for (i, j), v in x.items()))
    succ = {tour[a]: tour[a + 1] for a in range(n)}
    for (i, j), v in x.items():
        model.AddHint(v, 1 if succ[i] == j else 0)
    solver = _cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = _TIME_LIMIT
    solver.parameters.num_workers = 8
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status == _cp_model.OPTIMAL:
        return tour_cost <= round(solver.ObjectiveValue())
    if status == _cp_model.FEASIBLE:
        if solver.ObjectiveValue() < tour_cost:
            return False
        return solver.BestObjectiveBound() >= tour_cost
    return False


def _check(problem, solution):
    D = np.array(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] == 0 or not np.all(np.isfinite(D)):
        return False
    n = D.shape[0]
    tour = _as_int(solution, 1, shape=(n + 1,))
    if tour is None:
        return False
    if tour[0] != 0 or tour[-1] != 0:
        return False
    if n == 1:
        return True
    inner = tour[1:-1]
    if np.any(inner < 1) or np.any(inner >= n) or np.unique(inner).shape[0] != n - 1:
        return False
    steps = D[tour[:-1], tour[1:]]
    if np.any(steps <= 0):
        return False
    if n == 2:
        return True                      # [0, 1, 0] is the only tour
    if np.all(D == np.round(D)) and np.max(np.abs(D)) < 2 ** 40:
        Di = D.astype(np.int64)
    else:
        Di = np.round(D * 1e6).astype(np.int64)
    tour_cost = int(np.sum(Di[tour[:-1], tour[1:]]))
    return _optimum_check(Di, tour_cost, [int(v) for v in tour])


def is_solution(problem, solution) -> bool:
    """True iff solution is a closed tour from city 0 whose cost is optimal (proved with CP-SAT)."""
    return _run_guarded(_check, problem, solution)
