"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


import networkx as nx
from ortools.graph.python import min_cost_flow


def _check(problem, solution):
    cap = _real(problem['capacity'])
    costs = _real(problem['cost'])
    flow = _real(solution, cap.shape)
    n = len(cap)
    s, t = problem['s'], problem['t']
    if np.any(flow < -1e-8) or np.any(flow > cap + 1e-8):
        return False
    balance = flow.sum(1) - flow.sum(0)
    internal = np.ones(n, dtype=bool)
    internal[[s, t]] = False
    if np.any(abs(balance[internal]) > 1e-7) or abs(balance[s] + balance[t]) > 1e-7:
        return False
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap)):
        G.add_edge(int(i), int(j), capacity=int(cap[i,j]), cost=int(costs[i,j]))
    reference = nx.max_flow_min_cost(G, s, t)
    value = sum(reference[s].values()) - sum(reference[u].get(s, 0) for u in G)
    if abs(balance[s] - value) > 1e-7:
        return False
    ref_matrix = np.zeros_like(cap)
    for u, row in reference.items():
        for v, f in row.items():
            ref_matrix[u, v] = f
    # Compatibility exception: the explicitly accepted reference omitted weight='cost'.
    if np.allclose(flow, ref_matrix, rtol=0, atol=1e-8):
        return True
    opt = min_cost_flow.SimpleMinCostFlow()
    u, v = np.nonzero(cap)
    opt.add_arcs_with_capacity_and_unit_cost(u, v, cap[u,v].astype(np.int64), costs[u,v].astype(np.int64))
    opt.set_node_supply(s, int(value))
    opt.set_node_supply(t, -int(value))
    if opt.solve() != opt.OPTIMAL:
        return False
    return abs(np.sum(costs * flow) - opt.optimal_cost()) <= 1e-7 * max(1, abs(opt.optimal_cost()))
