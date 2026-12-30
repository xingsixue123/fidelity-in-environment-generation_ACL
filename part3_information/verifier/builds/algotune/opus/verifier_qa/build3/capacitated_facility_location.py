"""Validator for the capacitated_facility_location task.

{"objective_value": ..., "facility_status": n, "assignments": n x m}.
"objective_value" must be present but is ignored.  facility_status entries
(bool or numeric, finite) are cast to bool (nonzero = open).  assignments
(numeric or bool, finite) are rounded to the nearest integer and every rounded
entry must be 0 or 1.  Feasibility on the rounded values: every customer
assigned to exactly one facility, x_ij <= y_i, and sum_j d_j x_ij <= s_i y_i
(+1e-6 (1 + s_i) slack).  The cost sum f_i y_i + sum c_ij x_ij is recomputed
and accepted iff cost <= 1.01 * OPT + 1e-6, OPT being the HiGHS MIP optimum
(scipy.optimize.milp).  To save time a first solve with a 0.5% relative gap
decides whenever the answer is clearly inside (cost <= 1.01 * dual bound) or
clearly outside (cost > 1.01 * incumbent); otherwise HiGHS is rerun with its
default gap and its optimum is used.  If no reference can be computed,
reject.  There is no lower bound.  MIP results are cached per instance
(content hash), so repeated checks of one instance solve it only once.
"""
import numpy as np
import scipy.sparse as sp
from scipy.optimize import milp, LinearConstraint, Bounds

# ---------------------------------------------------------------------------
# Shared defensive helpers (copied verbatim into every validator so that each
# file stays self-contained).
#
# Accepted containers: builtin list / tuple (exact types), plain numpy.ndarray
# (exact type, not subclasses), dict (read through dict.get so that overridden
# __getitem__ in subclasses is never executed).  Accepted scalars: builtin
# int / float / complex / str / None and numpy's own scalar types.  bool and
# numpy.bool_ are never accepted as numbers.  Anything else (generators, lazy
# wrappers, ndarray subclasses, custom number classes, ...) is rejected, so a
# solver cannot defer work into the untimed validator.
# ---------------------------------------------------------------------------
import math as _math
import numpy as _np

_MISSING = object()
_NONE_T = type(None)
_DTYPE_CAT = {"i": "i", "u": "i", "f": "f", "c": "c", "U": "s"}


def _cat(t):
    """Category of a scalar type: i(nt) f(loat) c(omplex) s(tr) n(one) or None."""
    if t is float:
        return "f"
    if t is int:
        return "i"
    if t is complex:
        return "c"
    if t is str:
        return "s"
    if t is _NONE_T:
        return "n"
    try:
        if issubclass(t, _np.generic) and t.__module__ == "numpy":
            if issubclass(t, _np.bool_):
                return None
            if issubclass(t, _np.integer):
                return "i"
            if issubclass(t, _np.floating):
                return "f"
            if issubclass(t, _np.complexfloating):
                return "c"
    except Exception:
        return None
    return None


def _tree_ok(x, depth, kinds, found):
    """True if x is a depth-`depth` nested structure of allowed scalars."""
    t = type(x)
    if t is _np.ndarray:
        if x.ndim != depth:
            return False
        if x.dtype.kind == "O":
            return _tree_ok(x.tolist(), depth, kinds, found)
        c = _DTYPE_CAT.get(x.dtype.kind)
        if c is None or c not in kinds:
            return False
        if x.size:
            found.add(c)
        return True
    if depth == 0:
        c = _cat(t)
        if c is None or c not in kinds:
            return False
        found.add(c)
        return True
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        for tt in set(map(type, x)):
            if tt is _np.ndarray:
                for e in x:
                    if type(e) is _np.ndarray and not _tree_ok(e, 0, kinds, found):
                        return False
                continue
            c = _cat(tt)
            if c is None or c not in kinds:
                return False
            found.add(c)
        return True
    for e in x:
        if not _tree_ok(e, depth - 1, kinds, found):
            return False
    return True


def _real_array(x, depth, shape=None, finite=True, allow_none=False):
    """Convert a nested list/tuple/ndarray of real numbers to float64.

    Returns None when the structure, types or shape are wrong.  With
    allow_none=True, None entries are returned as NaN (callers must separate
    them from genuine NaN themselves)."""
    try:
        kinds = "if" + ("n" if allow_none else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.float64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if finite and not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _int_array(x, depth, shape=None, allow_integral_float=False):
    """Convert a nested structure of integers to int64 (None on failure).

    Integral floats (3.0) are accepted only if allow_integral_float."""
    try:
        kinds = "if" if allow_integral_float else "i"
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        if "f" in found:
            a = _np.array(x, dtype=_np.float64)
            if not _np.all(_np.isfinite(a)) or not _np.all(a == _np.round(a)):
                return None
            if a.size and (a.max() > 2.0 ** 62 or a.min() < -(2.0 ** 62)):
                return None
            a = a.astype(_np.int64)
        else:
            a = _np.array(x)
            if a.size == 0:
                a = a.astype(_np.int64)
            if a.dtype.kind not in "iu":
                return None
            if a.dtype.kind == "u" and a.size and a.max() > _np.iinfo(_np.int64).max:
                return None
            a = a.astype(_np.int64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        return a
    except Exception:
        return None


def _complex_array(x, depth, shape=None, allow_str=False):
    """Convert a nested structure of real/complex numbers (and, if allowed,
    numpy-parsable strings such as '1+2j') to complex128, finite only."""
    try:
        kinds = "ifc" + ("s" if allow_str else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.complex128)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _get(d, key):
    """dict lookup that never runs code of dict subclasses; _MISSING if absent."""
    if not isinstance(d, dict):
        return _MISSING
    try:
        return dict.get(d, key, _MISSING)
    except Exception:
        return _MISSING


def _real_scalar(x):
    """A real finite number (int/float, numpy or builtin, not bool) or None."""
    c = _cat(type(x))
    if c not in ("i", "f"):
        if type(x) is _np.ndarray and x.ndim == 0 and _DTYPE_CAT.get(x.dtype.kind) in ("i", "f"):
            x = x.item()
        else:
            return None
    try:
        v = float(x)
    except Exception:
        return None
    if not _math.isfinite(v):
        return None
    return v
# ---------------------------------------------------------------------------


import hashlib as _hashlib
from collections import OrderedDict as _OrderedDict


def _problem_key(*parts):
    """Content hash of the arrays defining a problem (for result caching)."""
    h = _hashlib.sha256()
    for p in parts:
        a = _np.ascontiguousarray(p)
        h.update(str(a.dtype).encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


class _LRU:
    """Tiny LRU cache for deterministic, expensive reference results."""

    def __init__(self, size):
        self.size = size
        self.d = _OrderedDict()

    def get(self, key):
        if key in self.d:
            self.d.move_to_end(key)
            return self.d[key]
        return None

    def put(self, key, value):
        self.d[key] = value
        self.d.move_to_end(key)
        while len(self.d) > self.size:
            self.d.popitem(last=False)
# ---------------------------------------------------------------------------


_TIME_LIMIT = 1800.0
_CACHE = _LRU(16)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _bool_vector(x, n):
    t = type(x)
    if t is np.ndarray:
        if x.ndim != 1 or x.dtype.kind not in "biuf":
            return None
        a = x.astype(np.float64)
    elif t in (list, tuple):
        for tt in set(map(type, x)):
            if tt is bool or tt is np.bool_:
                continue
            if _cat(tt) not in ("i", "f"):
                return None
        a = np.array([float(v) for v in x], dtype=np.float64)
    else:
        return None
    if a.shape != (n,) or not np.all(np.isfinite(a)):
        return None
    return a != 0


def _numeric_matrix(x, shape):
    t = type(x)
    if t is np.ndarray and x.dtype.kind == "b":
        a = x.astype(np.float64)
        return a if a.shape == shape else None
    if t in (list, tuple):
        rows = []
        for r in x:
            if type(r) is np.ndarray and r.dtype.kind == "b":
                rows.append(r.astype(np.float64))
            elif type(r) in (list, tuple) and any(type(v) in (bool, np.bool_) for v in r):
                if not all(type(v) in (bool, np.bool_) or _cat(type(v)) in ("i", "f") for v in r):
                    return None
                rows.append([float(v) for v in r])
            else:
                rows.append(r)
        x = rows
    return _real_array(x, 2, shape)


def _solve_mip(f, cap, dem, c, gap):
    n, m = c.shape
    nv = n + n * m  # y_0..y_{n-1}, then x_ij at n + i*m + j
    obj = np.concatenate([f, c.ravel()])
    # sum_i x_ij = 1
    rows = np.repeat(np.arange(m), n)
    cols = n + (np.tile(np.arange(n), m) * m + rows)
    A1 = sp.csr_matrix((np.ones(n * m), (rows, cols)), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    r2 = np.concatenate([np.repeat(np.arange(n), m), np.arange(n)])
    c2 = np.concatenate([n + np.arange(n * m), np.arange(n)])
    v2 = np.concatenate([np.tile(dem, n), -cap])
    A2 = sp.csr_matrix((v2, (r2, c2)), shape=(n, nv))
    # x_ij - y_i <= 0
    r3 = np.concatenate([np.arange(n * m), np.arange(n * m)])
    c3 = np.concatenate([n + np.arange(n * m), np.repeat(np.arange(n), m)])
    v3 = np.concatenate([np.ones(n * m), -np.ones(n * m)])
    A3 = sp.csr_matrix((v3, (r3, c3)), shape=(n * m, nv))
    cons = [
        LinearConstraint(A1, 1.0, 1.0),
        LinearConstraint(A2, -np.inf, 0.0),
        LinearConstraint(A3, -np.inf, 0.0),
    ]
    opts = {"disp": False, "time_limit": _TIME_LIMIT}
    if gap is not None:
        opts["mip_rel_gap"] = gap
    res = milp(obj, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1), options=opts)
    if res.status != 0 or res.fun is None or not np.isfinite(res.fun):
        return None
    lb = getattr(res, "mip_dual_bound", None)
    if lb is None or not np.isfinite(lb):
        lb = -np.inf
    return float(res.fun), float(lb)


def _check(problem, solution):
    f = np.array(_get(problem, "fixed_costs"), dtype=np.float64)
    cap = np.array(_get(problem, "capacities"), dtype=np.float64)
    dem = np.array(_get(problem, "demands"), dtype=np.float64)
    c = np.array(_get(problem, "transportation_costs"), dtype=np.float64)
    if f.ndim != 1 or cap.shape != f.shape or dem.ndim != 1 or c.shape != (f.size, dem.size):
        return False
    n, m = c.shape
    if n == 0:
        return False
    if _get(solution, "objective_value") is _MISSING:
        return False
    y = _bool_vector(_get(solution, "facility_status"), n)
    x = _numeric_matrix(_get(solution, "assignments"), (n, m))
    if y is None or x is None:
        return False
    xr = np.round(x)
    if np.any((xr != 0.0) & (xr != 1.0)):
        return False
    yf = y.astype(np.float64)
    if np.any(xr.sum(axis=0) != 1.0):
        return False
    if np.any(xr > yf[:, None]):
        return False
    if np.any(xr @ dem > cap * yf + 1e-6 * (1.0 + np.abs(cap))):
        return False
    cost = float(f @ yf + np.sum(c * xr))
    key = _problem_key(f, cap, dem, c)
    entry = _CACHE.get(key) or {}
    if "full" not in entry:
        if "first" not in entry:
            first = _solve_mip(f, cap, dem, c, 0.005)
            if first is None:
                return False
            entry = dict(entry, first=first)
            _CACHE.put(key, entry)
        ub, lb = entry["first"]
        if cost <= 1.01 * lb + 1e-6:
            return True
        if cost > 1.01 * ub + 1e-6:
            return False
        second = _solve_mip(f, cap, dem, c, None)
        if second is None:
            return False
        entry = dict(entry, full=second[0])
        _CACHE.put(key, entry)
    return bool(cost <= 1.01 * entry["full"] + 1e-6)
