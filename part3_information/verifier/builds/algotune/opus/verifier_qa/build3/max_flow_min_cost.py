"""Validator for the max_flow_min_cost task.

The answer is an n x n matrix of (real-valued, not necessarily integral)
flows.  Tolerance 1e-5 absolute throughout: flows >= -1e-5; flow <= capacity
+ 1e-5 on every ordered pair (so no flow on non-edges); no self-loop flow;
no pair carrying flow in both directions; conservation at every node other
than s and t; the net outflow of s equals the net inflow of t; total flow >=
reference max flow - 1e-5; cost sum(cost * flow) <= reference cost + 1e-5.

Reference: the task module's own solve (networkx.max_flow_min_cost on the same
graph).  NOTE: that call uses networkx's default weight key 'weight' while the
edges store their cost under 'cost', so the reference flow is a maximum flow
whose cost is NOT minimised.  The bar is the cost of that reference flow
(computed with the cost matrix); every true min-cost max flow passes.
"""
import networkx as nx
import numpy as np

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


_TOL = 1e-5
_CACHE = _LRU(16)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _reference(capacity, cost, s, t):
    n = len(capacity)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if capacity[i][j] > 0:
                G.add_edge(i, j, capacity=capacity[i][j], cost=cost[i][j])
    flow = nx.max_flow_min_cost(G, s, t)
    F = np.zeros((n, n))
    for i, row in flow.items():
        for j, f in row.items():
            F[i, j] = f
    return F


def _check(problem, solution):
    capacity = _get(problem, "capacity")
    cost = _get(problem, "cost")
    s = _get(problem, "s")
    t = _get(problem, "t")
    cap = np.array(capacity, dtype=np.float64)
    C = np.array(cost, dtype=np.float64)
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or C.shape != cap.shape:
        return False
    n = cap.shape[0]
    s, t = int(s), int(t)
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    F = _real_array(solution, 2, (n, n))
    if F is None:
        return False
    if np.any(F < -_TOL):
        return False
    if np.any(F > cap + _TOL):
        return False
    if np.any(np.abs(np.diag(F)) > _TOL):
        return False
    if np.any((F > _TOL) & (F.T > _TOL)):
        return False
    net = F.sum(axis=1) - F.sum(axis=0)  # outflow - inflow
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net[mask]) > _TOL):
        return False
    value = float(net[s])
    if abs(value + float(net[t])) > _TOL:
        return False
    key = _problem_key(cap, C, np.array([s, t]))
    cached = _CACHE.get(key)
    if cached is None:
        R = _reference(capacity, cost, s, t)
        ref_net = R.sum(axis=1) - R.sum(axis=0)
        cached = (float(ref_net[s]), float(np.sum(C * R)))
        _CACHE.put(key, cached)
    ref_value, ref_cost = cached
    if value < ref_value - _TOL:
        return False
    return bool(float(np.sum(C * F)) <= ref_cost + _TOL)
