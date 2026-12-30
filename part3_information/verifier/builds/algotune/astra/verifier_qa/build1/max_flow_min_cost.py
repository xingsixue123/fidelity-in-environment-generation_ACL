"""Standalone validator; see DECISIONS.md for the acceptance policy."""
import numpy as np

_NUMERIC_TYPES = tuple(np.dtype(code).type for code in (
    'bool', 'int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
    'uint64', 'float16', 'float32', 'float64', 'longdouble',
    'complex64', 'complex128', 'clongdouble'))


def _plain(value, active=None):
    """Permit materialized data only; never call user conversion protocols."""
    t = type(value)
    if any(t is cls for cls in (int, float, complex, bool, str, bytes, type(None), np.str_)):
        return True
    if any(t is cls for cls in _NUMERIC_TYPES):
        return True
    if t is np.ndarray and value.dtype.kind in "biufcUS":
        return True
    if not any(t is cls for cls in (list, tuple, dict, np.ndarray)):
        return False
    if active is None:
        active = set()
    if id(value) in active or len(active) > 64:
        return False
    active.add(id(value))
    try:
        if t is dict:
            return all(type(k) is str and _plain(v, active) for k, v in value.items())
        if t is np.ndarray:
            return value.dtype.kind == "O" and all(_plain(v, active) for v in value.flat)
        return all(_plain(v, active) for v in value)
    finally:
        active.remove(id(value))


def _array(value, complex_ok=False, finite=True):
    a = np.asarray(value)
    allowed = "biufcUS" if complex_ok else "biuf"
    if a.dtype.kind == "O":
        for v in a.flat:
            if type(v) in (int, float, bool) or (complex_ok and type(v) in (complex, str)):
                continue
            if type(v).__module__ == "numpy" and isinstance(v, (np.number, np.bool_)):
                if complex_ok or not np.iscomplexobj(v):
                    continue
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in allowed:
        raise ValueError("Invalid numeric dtype")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution):
            return False
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

import networkx as nx


def _check(problem, solution):
    cap, cost = _array(problem['capacity']), _array(problem['cost'])
    flow = _array(solution)
    n = len(cap)
    s, t = problem['s'], problem['t']
    eps = 1e-5
    if flow.shape != (n, n) or np.any(flow < -eps) or np.any(flow > cap + eps):
        return False
    if np.any(np.abs(np.diag(flow)) > eps) or np.any(np.minimum(flow, flow.T) > eps):
        return False
    balance = flow.sum(axis=1) - flow.sum(axis=0)
    interior = np.ones(n, dtype=bool)
    interior[[s, t]] = False
    if np.any(np.abs(balance[interior]) > eps) or abs(balance[s] + balance[t]) > eps:
        return False
    if balance[s] < -eps or balance[t] > eps:
        return False
    graph = nx.DiGraph()
    graph.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap > 0)):
        graph.add_edge(int(i), int(j), capacity=problem['capacity'][i][j], cost=problem['cost'][i][j])
    # Preserve the supplied reference literally: its edges carry `cost`, while
    # this call uses NetworkX's default `weight` attribute (zero when absent).
    ref = nx.max_flow_min_cost(graph, s, t)
    maxflow = sum(ref[s].values()) - sum(row.get(s, 0) for row in ref.values())
    mincost = sum(problem['cost'][i][j] * value for i, row in ref.items() for j, value in row.items())
    objective = np.sum(flow * cost)
    return np.isfinite(objective) and balance[s] >= maxflow - eps and objective <= mincost + eps
