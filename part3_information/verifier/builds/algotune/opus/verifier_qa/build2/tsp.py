"""Validator for the tsp task.

Accepts a tour of exactly n+1 integer city indices (integral floats / bools rejected) that starts and ends at city 0
and visits every other city exactly once, with every traversed distance > 0, whose cost does not exceed the optimum.
Optimality: for integer distances the tour cost is first compared with the assignment-problem lower bound; if they
differ, CP-SAT (same circuit model as the task's reference) must prove that no tour of cost <= cost - 1 exists
(INFEASIBLE -> accept, any cheaper tour found -> reject, undecided within the time limit -> reject).  For non-integer
distances the reference optimum is recomputed with CP-SAT and the cost must not exceed it (relative 1e-9).
For n <= 1 only the reference answer [0, 0] is accepted.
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

from ortools.sat.python import cp_model as _cp_model
from scipy.optimize import linear_sum_assignment as _lsa

_TIME_LIMIT_S = 600.0


def _circuit_model(D, n):
    model = _cp_model.CpModel()
    x = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                x[i, j] = model.NewBoolVar("x[%d,%d]" % (i, j))
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    return model, x


def _solver():
    solver = _cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = _TIME_LIMIT_S
    solver.parameters.log_search_progress = False
    return solver


def _no_cheaper_tour_int(Di, n, cost):
    """True iff CP-SAT proves there is no Hamiltonian circuit of total cost <= cost - 1."""
    model, x = _circuit_model(Di, n)
    obj = sum(int(Di[i, j]) * var for (i, j), var in x.items())
    model.Add(obj <= int(cost) - 1)
    model.Minimize(obj)
    solver = _solver()
    solver.parameters.stop_after_first_solution = True
    status = solver.Solve(model)
    return status == _cp_model.INFEASIBLE


def _optimum_float(D, n):
    model, x = _circuit_model(D, n)
    model.Minimize(sum(float(D[i, j]) * var for (i, j), var in x.items()))
    solver = _solver()
    status = solver.Solve(model)
    if status != _cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue())


def _assignment_bound(D, n):
    C = np.array(D, dtype=np.float64)
    big = float(np.sum(np.abs(C))) + 1.0
    np.fill_diagonal(C, big)
    r, c = _lsa(C)
    return float(C[r, c].sum())


def _check(problem, solution):
    D = np.array(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or not np.all(np.isfinite(D)):
        return False
    n = D.shape[0]
    tour = _int_array(_clean(solution))
    if n <= 1:
        return tour.shape == (2,) and tour.tolist() == [0, 0]
    if tour.shape != (n + 1,):
        return False
    if tour[0] != 0 or tour[-1] != 0:
        return False
    if not np.array_equal(np.sort(tour[:-1]), np.arange(n)):
        return False
    legs = D[tour[:-1], tour[1:]]
    if not np.all(legs > 0):
        return False
    cost = float(np.sum(legs))

    integral = bool(np.all(D == np.round(D))) and float(np.max(np.abs(D))) < 2 ** 40
    if integral:
        if cost <= _assignment_bound(D, n) + 1e-9:
            return True
        return _no_cheaper_tour_int(D.astype(np.int64), n, int(round(cost)))
    opt = _optimum_float(D, n)
    if opt is None:
        return False
    return bool(cost <= opt + 1e-9 * max(1.0, abs(opt)))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
