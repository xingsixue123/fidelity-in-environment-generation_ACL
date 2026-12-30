"""Validator for the max_flow_min_cost task.

Accepts an n x n matrix of finite real flows (need not be integral).  With tolerance 1e-5 (absolute): flows >= 0,
flows <= capacity (so no flow on non-edges, self-loops or against an edge), no flow in both directions of a pair,
conservation at every node other than s and t, matching source/sink balance, flow value >= the reference maximum
flow, and cost <= the reference minimum cost.  To stop many tiny tolerated violations from adding up, value,
conservation and cost are evaluated on the flow clipped to [0, capacity] on real edges and zero elsewhere.
The reference max flow / min cost come from OR-Tools (integer data) or networkx.max_flow_min_cost with the costs
as edge 'weight' otherwise (note: the task module stores costs under 'cost', which networkx ignores, so its solve()
returns an arbitrary max flow that is usually NOT min-cost and is rejected here); if the reference cannot be
computed the answer is rejected.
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

import networkx as _nx

try:
    from ortools.graph.python import max_flow as _ort_max_flow
    from ortools.graph.python import min_cost_flow as _ort_min_cost_flow
except Exception:  # pragma: no cover
    _ort_max_flow = None
    _ort_min_cost_flow = None

_TOL = 1e-5


def _reference_ortools(cap, cost, s, t):
    n = cap.shape[0]
    ii, jj = np.nonzero(cap > 0)
    if ii.size == 0:
        return 0.0, 0.0
    c = cap[ii, jj]
    w = cost[ii, jj]
    if not (np.all(c == np.round(c)) and np.all(w == np.round(w))):
        return None
    if np.max(np.abs(c)) > 2 ** 40 or np.max(np.abs(w)) > 2 ** 40:
        return None
    ci = c.astype(np.int64)
    wi = w.astype(np.int64)
    smf = _ort_max_flow.SimpleMaxFlow()
    for a, b, cc in zip(ii.tolist(), jj.tolist(), ci.tolist()):
        smf.add_arc_with_capacity(a, b, cc)
    if smf.solve(int(s), int(t)) != smf.OPTIMAL:
        return None
    fmax = int(smf.optimal_flow())
    mcf = _ort_min_cost_flow.SimpleMinCostFlow()
    for a, b, cc, ww in zip(ii.tolist(), jj.tolist(), ci.tolist(), wi.tolist()):
        mcf.add_arc_with_capacity_and_unit_cost(a, b, cc, ww)
    for v in range(n):
        mcf.set_node_supply(v, 0)
    mcf.set_node_supply(int(s), fmax)
    mcf.set_node_supply(int(t), -fmax)
    if mcf.solve() != mcf.OPTIMAL:
        return None
    return float(fmax), float(mcf.optimal_cost())


def _reference_networkx(cap, cost, s, t):
    n = cap.shape[0]
    G = _nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap > 0)):
        G.add_edge(int(i), int(j), capacity=float(cap[i, j]), weight=float(cost[i, j]))
    flow = _nx.max_flow_min_cost(G, int(s), int(t))
    value = sum(flow[int(s)].values()) - sum(flow[u][int(s)] for u in G.predecessors(int(s)))
    return float(value), float(_nx.cost_of_flow(G, flow))


def _reference(cap, cost, s, t):
    if _ort_max_flow is not None:
        try:
            r = _reference_ortools(cap, cost, s, t)
            if r is not None:
                return r
        except Exception:
            pass
    try:
        return _reference_networkx(cap, cost, s, t)
    except Exception:
        return None


def _check(problem, solution):
    cap = np.array(problem["capacity"], dtype=np.float64)
    cost = np.array(problem["cost"], dtype=np.float64)
    s = int(problem["s"])
    t = int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    F = _real_array(_clean(solution), shape=(n, n))

    capu = np.maximum(cap, 0.0)
    if np.any(F < -_TOL):
        return False
    if np.any(F > capu + _TOL):
        return False
    if np.any(np.diag(F) > _TOL):
        return False
    both = np.minimum(F, F.T)
    np.fill_diagonal(both, 0.0)
    if np.any(both > _TOL):
        return False

    Fe = np.where(cap > 0, np.clip(F, 0.0, capu), 0.0)
    out_f = Fe.sum(axis=1)
    in_f = Fe.sum(axis=0)
    net = out_f - in_f
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net[mask]) > _TOL):
        return False
    value = net[s]
    if abs(value - (-net[t])) > _TOL:
        return False

    ref = _reference(cap, cost, s, t)
    if ref is None:
        return False
    ref_value, ref_cost = ref
    if not value >= ref_value - _TOL:
        return False
    total_cost = float(np.sum(Fe * cost))
    return bool(total_cost <= ref_cost + _TOL)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
