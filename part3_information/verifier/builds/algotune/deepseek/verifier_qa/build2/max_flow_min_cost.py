"""Validator for the maximum-flow minimum-cost task."""
import numpy as np
import networkx as nx


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        capacity = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        s = int(problem['s'])
        t = int(problem['t'])
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        n = capacity.shape[0]
        if cost.shape != capacity.shape:
            return False
        if s < 0 or s >= n or t < 0 or t >= n:
            return False
        if not _is_seq(solution):
            return False
        flow = _numeric_array(solution)
        if flow is None or flow.ndim != 2 or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)):
            return False
        tol = 1e-5

        # Capacity / non-negativity on every matrix entry (including non-edges,
        # reverse directions and self loops).
        if np.any(flow < -tol):
            return False
        if np.any(flow > capacity + tol):
            return False
        if not np.all(np.isfinite(capacity)) or not np.all(np.isfinite(cost)):
            return False

        # Reference maximum flow with minimum cost.
        try:
            G = nx.DiGraph()
            G.add_nodes_from(range(n))
            for i in range(n):
                for j in range(n):
                    if capacity[i, j] > 0:
                        G.add_edge(i, j, capacity=float(capacity[i, j]),
                                   cost=float(cost[i, j]))
            ref = nx.max_flow_min_cost(G, s, t)
        except Exception:
            return False
        ref_flow = np.zeros((n, n), dtype=float)
        for i, nbrs in ref.items():
            for j, value in nbrs.items():
                ref_flow[int(i), int(j)] = float(value)
        ref_total = float(ref_flow[s, :].sum() - ref_flow[:, s].sum())
        ref_cost = float(np.sum(cost * ref_flow))

        net = flow.sum(axis=1) - flow.sum(axis=0)
        for i in range(n):
            if i != s and i != t and abs(net[i]) > tol:
                return False
        total = float(net[s])
        if abs(net[s] + net[t]) > tol:
            return False
        if total < ref_total - tol:
            return False
        total_cost = float(np.sum(cost * flow))
        if total_cost > ref_cost + tol:
            return False
        return True
    except Exception:
        return False
