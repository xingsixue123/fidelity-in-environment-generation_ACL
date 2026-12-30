"""Validator for capacitated_facility_location.

A solution is accepted iff
  * it is a dict with "objective_value", "facility_status" (n booleans) and "assignments" (n x m, 0/1),
  * the assignment is feasible: every customer is served by exactly one facility, only open facilities serve
    customers and every facility respects its capacity,
  * "objective_value" equals the cost of the returned (y, x) (rel. 1e-4),
  * the cost is optimal: it is no worse than a HiGHS MIP incumbent (rel. 1e-6) or lies within HiGHS' default
    relative MIP gap (1e-4) of the proven HiGHS lower bound.
"""
import math
import numbers
import warnings

import numpy as np
import scipy.sparse as sp
from scipy.optimize import Bounds, LinearConstraint, milp

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_BIN_TOL = 1e-6          # how far a 0/1 value may be from 0 or 1
_OBJ_REPORT_RTOL = 1e-4  # reported objective_value vs. recomputed cost
_OPT_RTOL = 1e-6         # slack w.r.t. the MIP incumbent
_GAP_RTOL = 1e-4         # HiGHS default mip_rel_gap (the reference's own optimality criterion)


def _binary(arr):
    """Round an array whose entries must be (numerically) 0/1. None if some entry is not."""
    r = np.round(arr)
    if np.any(np.abs(arr - r) > _BIN_TOL) or np.any((r != 0.0) & (r != 1.0)):
        return None
    return r


def _solve_mip(f, s, d, C):
    """Solve the CFLP with HiGHS (scipy.optimize.milp). Returns (incumbent objective, proven lower bound)."""
    n, m = C.shape
    nv = n + n * m  # variables: y_0..y_{n-1}, then x_{ij} at n + i*m + j
    c = np.concatenate([f, C.ravel()])
    # sum_i x_ij = 1  (one row per customer j)
    A1 = sp.hstack([sp.csr_matrix((m, n)), sp.kron(sp.csr_matrix(np.ones((1, n))), sp.identity(m))]).tocsr()
    # sum_j d_j x_ij - s_i y_i <= 0
    A2 = sp.hstack([-sp.diags(s), sp.kron(sp.identity(n), sp.csr_matrix(d[None, :]))]).tocsr()
    # x_ij - y_i <= 0
    A3 = sp.hstack([-sp.kron(sp.identity(n), sp.csr_matrix(np.ones((m, 1)))), sp.identity(n * m)]).tocsr()
    cons = [LinearConstraint(A1, 1.0, 1.0), LinearConstraint(A2, -np.inf, 0.0), LinearConstraint(A3, -np.inf, 0.0)]
    res = milp(c, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0.0, 1.0), options={"disp": False})
    if res.status != 0 or res.x is None or res.fun is None:
        return None
    ub = float(res.fun)
    lb = getattr(res, "mip_dual_bound", None)
    lb = float(lb) if lb is not None and math.isfinite(float(lb)) else ub
    return ub, min(lb, ub)


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64).ravel()
    s = np.asarray(problem["capacities"], dtype=np.float64).ravel()
    d = np.asarray(problem["demands"], dtype=np.float64).ravel()
    C = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = f.size, d.size
    C = C.reshape(n, m)

    if not isinstance(solution, dict):
        return False
    if not all(k in solution for k in ("objective_value", "facility_status", "assignments")):
        return False

    reported = _as_real_scalar(solution["objective_value"])
    if reported is None:
        return False

    y = _as_real_array(solution["facility_status"], shape=(n,), allow_bool=True)
    x = _as_real_array(solution["assignments"], shape=(n, m), allow_bool=True)
    if y is None or x is None:
        return False
    y = _binary(y)
    x = _binary(x)
    if y is None or x is None:
        return False

    # every customer served exactly once
    if m and not np.all(x.sum(axis=0) == 1.0):
        return False
    # only open facilities serve customers
    if np.any(x > y[:, None]):
        return False
    # capacities
    load = x @ d
    if np.any(load > s * y + 1e-6 * np.maximum(1.0, np.abs(s))):
        return False

    cost = float(f @ y + np.sum(C * x))
    if abs(reported - cost) > _OBJ_REPORT_RTOL * max(1.0, abs(cost)):
        return False

    mip = _solve_mip(f, s, d, C)
    if mip is None:
        return False
    ub, lb = mip
    threshold = max(ub + _OPT_RTOL * max(1.0, abs(ub)), lb + _GAP_RTOL * max(1.0, abs(lb)) / (1.0 - _GAP_RTOL))
    return cost <= threshold
