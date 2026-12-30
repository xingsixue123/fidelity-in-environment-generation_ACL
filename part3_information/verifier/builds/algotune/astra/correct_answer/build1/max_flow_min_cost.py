"""Standalone solution validator for max_flow_min_cost."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity, cost = np.asarray(problem["capacity"], float), np.asarray(problem["cost"], float)
        n = len(capacity)
        s, t = int(problem["s"]), int(problem["t"])
        flow = _real(solution, (n, n))
        if np.any(flow < -1e-8) or np.any(flow > capacity + 1e-8):
            return False
        if np.any(np.abs(flow[capacity == 0]) > 1e-9):
            return False
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        internal = np.ones(n, dtype=bool)
        internal[[s, t]] = False
        if np.any(np.abs(balance[internal]) > 1e-7) or abs(balance[s] + balance[t]) > 1e-7:
            return False
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i, j in zip(*np.nonzero(capacity)):
            # The generator produces integer capacities and costs.
            G.add_edge(int(i), int(j), capacity=int(capacity[i, j]), weight=int(cost[i, j]))
        ref = nx.max_flow_min_cost(G, s, t, weight="weight")
        value = sum(ref[s].values()) - sum(ref[i].get(s, 0) for i in G)
        optimal_cost = nx.cost_of_flow(G, ref, weight="weight")
        actual_cost = float(np.sum(flow * cost))
        return bool(abs(balance[s] - value) <= 1e-7 and np.isfinite(actual_cost) and
                    abs(actual_cost-optimal_cost) <= 1e-7 * max(1.0, abs(optimal_cost)))
    except Exception:
        return False
