"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity, cost = _array(problem["capacity"]), _array(problem["cost"])
        n = len(capacity)
        flow = _array(solution, (n, n))
        s, t = int(problem["s"]), int(problem["t"])
        if np.any(flow < -1e-8) or np.any(flow > capacity + 1e-8) or np.any(np.abs(flow[capacity == 0]) > 1e-8):
            return False
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        interior = np.ones(n, dtype=bool)
        interior[[s, t]] = False
        if np.any(np.abs(balance[interior]) > 1e-7) or abs(balance[s] + balance[t]) > 1e-7:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i, j in zip(*np.nonzero(capacity)):
            graph.add_edge(int(i), int(j), capacity=float(capacity[i, j]), weight=float(cost[i, j]))
        # Generated capacities/costs are integers: keep network simplex exact.
        for _, _, data in graph.edges(data=True):
            data["capacity"] = int(data["capacity"])
            data["weight"] = int(data["weight"])
        reference = nx.max_flow_min_cost(graph, s, t, weight="weight")
        value = sum(reference[s].values()) - sum(reference[i].get(s, 0) for i in graph)
        objective = sum(cost[i, j] * f for i, row in reference.items() for j, f in row.items())
        actual = np.sum(cost * flow)
        return bool(np.isfinite(actual) and abs(balance[s] - value) <= 1e-7
                    and abs(actual - objective) <= 1e-6 + 1e-10 * abs(objective))
    except Exception:
        return False
