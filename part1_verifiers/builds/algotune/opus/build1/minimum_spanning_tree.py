"""Validator for minimum_spanning_tree.

A solution is accepted iff it is {"mst_edges": [[u, v, w], ...]} where
  * every item is a triple of an endpoint pair (ints, either orientation) and a weight, the pair is an edge of the
    input graph and w equals that edge's weight (rel. 1e-6),
  * no edge is listed twice, the edges form a forest (no cycle) and there are exactly num_nodes - c of them
    (c = number of connected components, so a spanning tree when the graph is connected, a spanning forest
    otherwise -- networkx' behaviour),
  * the total weight equals the minimum spanning tree/forest weight (rel. 1e-9).
Any minimum spanning tree is accepted (weights are rounded to 3 decimals, so ties are common). The order of the
list is not checked: the description asks for (u, v) order but its own example is sorted by weight.
"""
import math
import numbers
import warnings

import numpy as np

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



class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _check(problem, solution):
    n = int(problem["num_nodes"])
    weights = {}
    for e in problem["edges"]:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        if u == v:
            continue
        weights[(min(u, v), max(u, v))] = w          # later duplicates overwrite (as networkx.Graph does)

    # optimal forest weight and component count (Kruskal)
    dsu = _DSU(n)
    best = 0.0
    n_edges_opt = 0
    for (u, v), w in sorted(weights.items(), key=lambda kv: kv[1]):
        if dsu.union(u, v):
            best += w
            n_edges_opt += 1

    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    edges = solution["mst_edges"]
    if isinstance(edges, np.ndarray):
        edges = edges.tolist()
    if not isinstance(edges, (list, tuple)) or len(edges) != n_edges_opt:
        return False

    dsu = _DSU(n)
    seen = set()
    total = 0.0
    for item in edges:
        if isinstance(item, np.ndarray):
            item = item.tolist()
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            return False
        uv = _as_int_array([item[0], item[1]], shape=(2,))
        w = _as_real_scalar(item[2])
        if uv is None or w is None:
            return False
        u, v = int(uv[0]), int(uv[1])
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return False
        key = (min(u, v), max(u, v))
        if key in seen or key not in weights:
            return False
        seen.add(key)
        wt = weights[key]
        if abs(w - wt) > 1e-6 * max(1.0, abs(wt)):
            return False
        if not dsu.union(u, v):
            return False                               # cycle
        total += wt
    return total <= best + 1e-9 * max(1.0, abs(best))
