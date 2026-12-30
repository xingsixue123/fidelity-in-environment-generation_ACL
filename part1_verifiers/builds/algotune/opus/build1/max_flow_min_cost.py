"""Validator for max_flow_min_cost.

The answer is an n x n flow matrix F. It is accepted iff
  * F is finite and real, 0 <= F_ij <= capacity_ij (tolerance 1e-6 * max(1, max capacity); entries without an
    edge must be 0),
  * flow is conserved at every node other than s and t (same tolerance),
  * the flow value (net outflow of s) equals the maximum flow value (rel. 1e-6),
  * its cost sum_ij F_ij * cost_ij is minimal among maximum flows (<= optimum + 1e-6 relative).
The optimum is computed with networkx.max_flow_min_cost using the "cost" edge attribute. NOTE: the task's
reference solve() calls nx.max_flow_min_cost without weight="cost", i.e. it ignores the costs and returns an
arbitrary maximum flow; such flows are rejected here because the description asks for a minimum-cost maximum flow.
Fractional optimal flows are accepted.
"""
import math
import numbers
import warnings

import networkx as nx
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


_TOL = 1e-6


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=np.float64)
    cost = np.asarray(problem["cost"], dtype=np.float64)
    s, t = int(problem["s"]), int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    if isinstance(solution, dict):
        return False
    F = _as_real_array(solution, shape=(n, n))
    if F is None:
        return False

    tol = _TOL * max(1.0, float(np.max(cap, initial=0.0)))
    if np.any(F < -tol) or np.any(F > np.maximum(cap, 0.0) + tol):
        return False
    net = F.sum(axis=1) - F.sum(axis=0)                 # outflow - inflow
    inner = np.ones(n, dtype=bool)
    inner[[s, t]] = False
    if np.any(np.abs(net[inner]) > tol * max(1.0, math.sqrt(n))):
        return False
    value = float(net[s])
    sol_cost = float(np.sum(F * cost))

    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    rows, cols = np.nonzero(cap > 0)
    integral = bool(np.all(cap == np.round(cap)) and np.all(cost == np.round(cost)))
    conv = (lambda v: int(round(v))) if integral else float   # network simplex is exact on integers
    for i, j in zip(rows.tolist(), cols.tolist()):
        G.add_edge(i, j, capacity=conv(cap[i, j]), cost=conv(cost[i, j]))
    flow = nx.max_flow_min_cost(G, s, t, capacity="capacity", weight="cost")
    best_value = float(sum(flow[s].values()) - sum(flow[u][s] for u in G.predecessors(s)))
    best_cost = float(nx.cost_of_flow(G, flow, weight="cost"))

    if abs(value - best_value) > _TOL * max(1.0, abs(best_value)):
        return False
    return sol_cost <= best_cost + _TOL * max(1.0, abs(best_cost))
