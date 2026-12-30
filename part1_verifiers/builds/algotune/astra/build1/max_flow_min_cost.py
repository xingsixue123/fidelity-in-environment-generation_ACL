"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity, costs = _real(problem["capacity"]), _real(problem["cost"])
        flow = _real(solution)
        n = len(capacity)
        if flow.shape != (n,n):
            return False
        if np.any(flow < -1e-8) or np.any(flow > capacity + 1e-8):
            return False
        if np.any(np.abs(flow[capacity == 0]) > 1e-8):
            return False
        s, t = int(problem["s"]), int(problem["t"])
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        other = np.ones(n, dtype=bool)
        other[[s,t]] = False
        if np.any(np.abs(balance[other]) > 1e-7) or abs(balance[s]+balance[t]) > 1e-7:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i,j in zip(*np.nonzero(capacity)):
            # Generated capacities and costs are integers. Preserve exact arithmetic.
            graph.add_edge(int(i), int(j), capacity=int(capacity[i,j]), weight=int(costs[i,j]))
        reference = nx.max_flow_min_cost(graph, s, t, capacity="capacity", weight="weight")
        optimum_flow = sum(reference[s].values()) - sum(reference[i].get(s,0) for i in graph)
        optimum_cost = nx.cost_of_flow(graph, reference, weight="weight")
        actual_cost = float(np.sum(flow * costs))
        return bool(abs(balance[s]-optimum_flow) <= 1e-7 and abs(actual_cost-optimum_cost) <= 1e-6)
    except Exception:
        return False
