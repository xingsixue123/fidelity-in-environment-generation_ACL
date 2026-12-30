"""Standalone solution validator for max_flow_min_cost."""
import numpy as np


def _data(value, strings=False, none=False, depth=0):
    """Admit materialized builtin data only, without invoking user protocols."""
    if depth > 64:
        raise ValueError("Nested or cyclic data")
    t = type(value)
    if t is np.ndarray:
        if value.dtype.kind in "biufc" or (strings and value.dtype.kind in "US"):
            return value
        if value.dtype.kind == "O":
            return _data(value.tolist(), strings, none, depth + 1)
        raise ValueError("Unsupported array dtype")
    if t in (list, tuple):
        return [_data(v, strings, none, depth + 1) for v in value]
    if t in (bool, int, float, complex):
        return value
    if isinstance(value, np.generic) and t.__module__ == "numpy" and value.dtype.kind in "biufc":
        return value
    if strings and t is str:
        return value
    if none and value is None:
        return value
    raise ValueError("Not materialized numeric data")


def _array(value, shape=None, *, complex_ok=False, finite=True):
    raw = np.asarray(_data(value, strings=complex_ok))
    if not complex_ok and raw.dtype.kind not in "biuf":
        raise ValueError("Expected real numbers")
    a = np.array(raw, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite answer")
    return a


def _ints(value, shape=None, *, integral_floats=False):
    clean = _data(value)
    allowed = "iuf" if integral_floats else "iu"
    def valid_types(v):
        if type(v) is list:
            return all(valid_types(item) for item in v)
        if type(v) is np.ndarray:
            return v.dtype.kind in allowed or v.size == 0
        if type(v) is int or (integral_floats and type(v) is float):
            return True
        return isinstance(v, np.generic) and v.dtype.kind in allowed
    if not valid_types(clean):
        raise ValueError("Expected integer indices, without booleans")
    a = np.asarray(clean)
    if a.size == 0 and type(value) in (list, tuple):
        a = a.astype(np.int64)
    if a.dtype.kind not in ("iuf" if integral_floats else "iu"):
        raise ValueError("Expected integer indices")
    if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(a < -(2**63)) or np.any(a >= 2**63):
        raise ValueError("Index overflow")
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong index shape")
    return a.astype(np.int64)


def _dict(value):
    if type(value) is not dict or any(type(k) is not str for k in value):
        raise ValueError("Expected a plain string-keyed dictionary")
    return value

import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem['capacity'], dtype=float)
        costs = np.asarray(problem['cost'], dtype=float)
        F = _array(solution, cap.shape)
        s, t = problem['s'], problem['t']
        tol = 1e-5
        if np.any(F < -tol) or np.any(F > cap + tol) or np.any(np.abs(np.diag(F)) > tol):
            return False
        if np.any((F > tol) & (F.T > tol)):
            return False
        net = F.sum(axis=1) - F.sum(axis=0)
        internal = np.ones(len(F), dtype=bool)
        internal[[s, t]] = False
        if np.any(np.abs(net[internal]) > tol) or abs(net[s] + net[t]) > tol or net[s] < -tol:
            return False
        G = nx.DiGraph()
        G.add_nodes_from(range(len(F)))
        for i, j in zip(*np.nonzero(cap > 0)):
            G.add_edge(int(i), int(j), capacity=problem['capacity'][i][j], weight=problem['cost'][i][j])
        ref = nx.max_flow_min_cost(G, s, t)
        flow = sum(ref[s].values()) - sum(row.get(s, 0) for row in ref.values())
        cost = nx.cost_of_flow(G, ref)
        actual_cost = np.sum(F * costs)
        return bool(np.isfinite(actual_cost) and net[s] >= flow - tol and actual_cost <= cost + tol)
    except Exception:
        return False
