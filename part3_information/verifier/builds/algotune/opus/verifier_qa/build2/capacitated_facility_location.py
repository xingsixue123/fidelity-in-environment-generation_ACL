"""Validator for the capacitated_facility_location task.

Accepts a dict with 'objective_value' (must be present; its value is ignored), 'facility_status' (n entries, cast to
bool: bools or numbers, any nonzero = open; non-finite rejected) and 'assignments' (n x m, finite, rounded to 0/1
with clip(round(x), 0, 1)).  On the rounded assignment: every customer is served by exactly one facility, only open
facilities serve customers, and every facility's served demand is <= its capacity (+1e-6 * max(1, capacity)).
The cost is recomputed from facility_status and the rounded assignment and must be <= 1.01 * OPT + 1e-6, where OPT is
the HiGHS MIP optimum of the same model the task solves (HiGHS called directly; the answer is passed as a start
solution and the run stops as soon as the dual / primal bounds decide the 1% test).  If the MIP cannot be solved
far enough to decide, the answer is rejected.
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

import highspy as _highspy

_TIME_LIMIT_S = 900.0


def _build_lp(f, s, d, c):
    n, m = c.shape
    ncol = n + n * m
    nrow = m + n + n * m
    starts = [0]
    index = []
    value = []
    # y_i columns
    for i in range(n):
        index.append(m + i)
        value.append(-float(s[i]))
        base = m + n + i * m
        index.extend(range(base, base + m))
        value.extend([-1.0] * m)
        starts.append(len(index))
    # x_ij columns
    for i in range(n):
        for j in range(m):
            index.extend((j, m + i, m + n + i * m + j))
            value.extend((1.0, float(d[j]), 1.0))
            starts.append(len(index))
    lp = _highspy.HighsLp()
    lp.num_col_ = ncol
    lp.num_row_ = nrow
    lp.col_cost_ = np.concatenate([f, c.reshape(-1)]).astype(np.float64)
    lp.col_lower_ = np.zeros(ncol)
    lp.col_upper_ = np.ones(ncol)
    inf = _highspy.kHighsInf
    row_lower = np.concatenate([np.ones(m), np.full(n, -inf), np.full(n * m, -inf)])
    row_upper = np.concatenate([np.ones(m), np.zeros(n), np.zeros(n * m)])
    lp.row_lower_ = row_lower
    lp.row_upper_ = row_upper
    lp.a_matrix_.format_ = _highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = np.array(starts, dtype=np.int32)
    lp.a_matrix_.index_ = np.array(index, dtype=np.int32)
    lp.a_matrix_.value_ = np.array(value, dtype=np.float64)
    lp.integrality_ = [_highspy.HighsVarType.kInteger] * ncol
    return lp


def _bounds(h):
    info = h.getInfo()
    pb = float(info.objective_function_value)
    db = float(info.mip_dual_bound)
    status = h.getModelStatus()
    has_primal = info.primal_solution_status == _highspy.SolutionStatus.kSolutionStatusFeasible
    return status, pb if has_primal else math.inf, db


def _within_one_percent_of_opt(f, s, d, c, y, x, cost):
    """Decide cost <= 1.01 * OPT + 1e-6 with HiGHS; returns True / False (False also when undecidable)."""
    h = _highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", _TIME_LIMIT_S)
    h.setOptionValue("mip_rel_gap", 0.009)
    # Stop (and reject) as soon as HiGHS finds a solution cheaper than (cost - 1e-6) / 1.01.
    h.setOptionValue("objective_target", (cost - 1e-6) / 1.01 - 1e-9 * max(1.0, abs(cost)))
    h.passModel(_build_lp(f, s, d, c))
    try:
        start = _highspy.HighsSolution()
        start.col_value = np.concatenate([y, x.reshape(-1)]).astype(np.float64).tolist()
        h.setSolution(start)
    except Exception:
        pass
    for gap in (0.009, 1e-4):
        h.setOptionValue("mip_rel_gap", gap)
        h.run()
        status, pb, db = _bounds(h)
        if status == _highspy.HighsModelStatus.kInfeasible:
            return False
        if math.isfinite(db) and cost <= 1.01 * db + 1e-6:
            return True
        if math.isfinite(pb) and cost > 1.01 * pb + 1e-6:
            return False
        if status == _highspy.HighsModelStatus.kOptimal and gap == 1e-4:
            return bool(math.isfinite(pb) and cost <= 1.01 * pb + 1e-6)
        if status not in (_highspy.HighsModelStatus.kOptimal,):
            return False  # time limit / error before the test could be decided
    return False


def _check(problem, solution):
    f = np.array(problem["fixed_costs"], dtype=np.float64)
    s = np.array(problem["capacities"], dtype=np.float64)
    d = np.array(problem["demands"], dtype=np.float64)
    c = np.array(problem["transportation_costs"], dtype=np.float64)
    if f.ndim != 1 or s.shape != f.shape or d.ndim != 1 or c.shape != (f.size, d.size):
        return False
    n, m = c.shape
    if not issubclass(type(solution), dict):
        return False
    raw = {k: v for k, v in dict.items(solution) if type(k) is str}
    if "objective_value" not in raw:
        return False  # must be present; its value is ignored (never read) because the cost is recomputed
    status = _real_array(_get(_clean({"v": _get(raw, "facility_status")}), "v"), shape=(n,))
    y = (status != 0).astype(np.float64)
    assign = _get(_clean({"v": _get(raw, "assignments")}), "v")
    x = np.clip(np.round(_real_array(assign, shape=(n, m))), 0.0, 1.0)

    if not np.all(x.sum(axis=0) == 1.0):
        return False
    if np.any(x > y[:, None]):
        return False
    load = x @ d
    if np.any(load > s * y + 1e-6 * np.maximum(1.0, np.abs(s))):
        return False
    cost = float(f @ y + np.sum(c * x))
    return _within_one_percent_of_opt(f, s, d, c, y, x, cost)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
