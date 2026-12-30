"""Validator for task `max_flow_min_cost`: is_solution(problem, solution) -> bool (see DECISIONS.md)."""
# ----------------------------------------------------------------------------------------------
# Shared hardening helpers (duplicated in every validator file so each file is self-contained).
#   * the solution is first converted to plain python / numpy data by reading the *raw storage* of
#     list / tuple / dict / ndarray objects (subclasses with overridden __getitem__/__iter__/__array__
#     cannot defer work into the validator); any other exotic object is rejected;
#   * validators never mutate `problem` or `solution`, never raise (any exception -> False).
# ----------------------------------------------------------------------------------------------
import math
import types as _types
import warnings

import numpy as _np_real


def _snapshot(mod):
    """Copy of a module namespace taken at import time: later monkeypatching of numpy functions
    (np.allclose = ..., np.linalg.norm = ...) cannot influence the checks below."""
    ns = _types.SimpleNamespace()
    for _k, _v in list(vars(mod).items()):
        if not _k.startswith('__'):
            setattr(ns, _k, _v)
    return ns


np = _snapshot(_np_real)
np.linalg = _snapshot(_np_real.linalg)


class _Bad(Exception):
    pass


_MISSING = object()
_FASTTYPES = {float, int, np.float64, np.float32, np.int64, np.int32, np.int16, np.int8,
              np.uint64, np.uint32, np.uint16, np.uint8}


def _exact_int(x):
    return int.__add__(x, 0)


def _exact_float(x):
    return float.__add__(x, 0.0)


def _clean(x, allow_complex=False, allow_str=False, allow_none=False, _d=0, _budget=None):
    """Return a plain structure (lists / dicts / ndarrays / python scalars) or raise _Bad."""
    if _d > 6:
        raise _Bad("too deep")
    t = type(x)
    if t is float or t is int or t is bool:
        return x
    if isinstance(x, np.ndarray):
        a = np.asarray(x)                       # strips subclasses, reads the raw buffer
        k = a.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex) or (k in 'SU' and allow_str):
            return a
        raise _Bad("bad dtype")
    if isinstance(x, np.generic):
        k = x.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex):
            return x
        raise _Bad("bad numpy scalar")
    if isinstance(x, int):
        return _exact_int(x)
    if isinstance(x, float):
        return _exact_float(x)
    if isinstance(x, (list, tuple)):
        items = list(list.__iter__(x)) if isinstance(x, list) else list(tuple.__iter__(x))
        ts = set(map(type, items))
        if ts <= _FASTTYPES:
            return items
        return [_clean(e, allow_complex, allow_str, allow_none, _d + 1) for e in items]
    if allow_complex and isinstance(x, complex):
        return complex.__add__(x, 0j)
    if allow_str and isinstance(x, str):
        return str.__str__(x)
    if allow_none and x is None:
        return None
    raise _Bad("unsupported type %s" % t)


def _dget(d, key):
    """Raw dict access (bypasses overridden __getitem__ of dict subclasses)."""
    if not isinstance(d, dict):
        raise _Bad("not a dict")
    v = dict.get(d, key, _MISSING)
    if v is _MISSING:
        raise _Bad("missing key %r" % (key,))
    return v


def _has(d, key):
    return isinstance(d, dict) and dict.get(d, key, _MISSING) is not _MISSING


def _arr(x, kinds='biuf', shape=None, ndim=None, allow_complex=False):
    """Convert to ndarray with a checked dtype kind (strings / None / objects rejected)."""
    a = np.asarray(_clean(x, allow_complex=allow_complex))
    if a.dtype.kind not in kinds:
        raise _Bad("dtype kind %s" % a.dtype.kind)
    if ndim is not None and a.ndim != ndim:
        raise _Bad("ndim")
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("shape")
    return a


def _farr(x, shape=None, ndim=None, finite=True):
    a = _arr(x, 'biuf', shape=shape, ndim=ndim).astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise _Bad("non finite")
    return a


def _parr(x, shape=None, ndim=None):
    """float64 array built from the (trusted) problem data."""
    a = np.array(x, dtype=np.float64)
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("problem shape")
    if ndim is not None and a.ndim != ndim:
        raise _Bad("problem ndim")
    return a


def _int_index_array(x, integral_floats=False):
    """1-d int64 array from list/ndarray of ints (optionally integral floats); bools rejected."""
    a = np.asarray(_clean(x))
    if a.ndim != 1:
        raise _Bad("ndim")
    k = a.dtype.kind
    if k in 'iu':
        return a.astype(np.int64)
    if k == 'f' and integral_floats:
        if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)) or np.any(np.abs(a) > 2 ** 52):
            raise _Bad("non integral")
        return a.astype(np.int64)
    if a.size == 0:
        return np.zeros(0, dtype=np.int64)
    raise _Bad("not ints")


def _run(check, problem, solution):
    """Run `check` and map every failure to False."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(check(problem, solution))
    except Exception:                    # never raise
        return False
# ----------------------------------------------------------------------------------------------

# max_flow_min_cost: real-valued flows allowed; tolerance 1e-5 (absolute) on non-negativity, capacities (which also
# forbids flow on absent edges / self loops / both directions), conservation, source-sink balance; the flow value
# must reach the reference maximum flow and the cost must not exceed the reference minimum cost.
import networkx as nx

_TOL = 1e-5


def _reference(cap, cost, s, t):
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(n):
            if cap[i][j] > 0:
                ci, cj = cap[i][j], cost[i][j]
                G.add_edge(i, j, capacity=ci.item() if hasattr(ci, 'item') else ci,
                           cost=cj.item() if hasattr(cj, 'item') else cj)
    flow = nx.max_flow_min_cost(G, s, t)
    F = np.zeros((n, n))
    for i, row in flow.items():
        for j, f in row.items():
            F[i, j] = f
    return F


def _check(problem, solution):
    capl = _dget(problem, 'capacity')
    costl = _dget(problem, 'cost')
    s = _dget(problem, 's')
    t = _dget(problem, 't')
    # keep the integer type of the data when it is integral (exact reference arithmetic)
    cap = np.array(capl)
    cost = np.array(costl)
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    s, t = int(s), int(t)
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    F = _farr(solution, shape=(n, n))
    capf = cap.astype(np.float64)
    costf = cost.astype(np.float64)
    if np.any(F < -_TOL):
        return False
    if np.any(F > capf + _TOL):                                  # capacity (absent edges, self loops, reverse edges)
        return False
    if np.any((F > _TOL) & (F.T > _TOL)):                        # flow in both directions of an edge
        return False
    if np.any(np.abs(np.diag(F)) > _TOL):                        # self loops
        return False
    net = F.sum(axis=1) - F.sum(axis=0)                          # outflow - inflow
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net[mask]) > _TOL):                         # conservation
        return False
    if abs(net[s] + net[t]) > _TOL:                              # source / sink balance
        return False
    value = float(net[s])
    total_cost = float(np.sum(F * costf))
    Fref = _reference(cap, cost, s, t)                           # failure -> exception -> rejected
    ref_value = float(Fref.sum(axis=1)[s] - Fref.sum(axis=0)[s])
    ref_cost = float(np.sum(Fref * costf))
    if value < ref_value - _TOL:
        return False
    return bool(total_cost <= ref_cost + _TOL)


def is_solution(problem, solution):
    return _run(_check, problem, solution)
