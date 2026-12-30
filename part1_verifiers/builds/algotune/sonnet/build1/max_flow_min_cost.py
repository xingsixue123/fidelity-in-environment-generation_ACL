"""Validator for max_flow_min_cost: the returned matrix f must be a feasible s-t flow (0 <= f <= capacity, flow
conservation at every node other than s and t), of maximum value and of minimum cost among maximum flows.
The optimum (value, cost) is computed from a networkx max-flow / min-cost-flow solve."""
import numpy as np
import networkx as nx


def _opt(capacity, cost, s, t):
    n = capacity.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    ii, jj = np.nonzero(capacity > 0)
    for i, j in zip(ii.tolist(), jj.tolist()):
        # NOTE: networkx minimises the edge attribute named 'weight' (the task module's reference stores the cost
        # under the name 'cost' and therefore minimises nothing); here the cost is stored as 'weight'.
        G.add_edge(i, j, capacity=capacity[i, j].item(), weight=cost[i, j].item())
    value = nx.maximum_flow_value(G, s, t)
    flow = nx.max_flow_min_cost(G, s, t, capacity='capacity', weight='weight')
    total = 0
    for i, row in flow.items():
        for j, f in row.items():
            total += f * cost[i, j].item()
    return value, total


def is_solution(problem, solution):
    try:
        cap = np.asarray(problem['capacity'])
        cost = np.asarray(problem['cost'])
        s = int(problem['s'])
        t = int(problem['t'])
        n = cap.shape[0]
        if cap.ndim != 2 or cap.shape != (n, n) or cost.shape != (n, n):
            return False
        f = np.asarray(solution)
        if f.dtype.kind not in 'iuf' or f.shape != (n, n):
            return False
        f = f.astype(np.float64)
        if not np.all(np.isfinite(f)):
            return False
        capf = cap.astype(np.float64)
        tol = 1e-7
        if np.any(f < -tol) or np.any(f > capf + tol * np.maximum(1.0, capf)):
            return False
        if s == t:
            return False
        # flow conservation
        net = f.sum(axis=1) - f.sum(axis=0)  # outflow - inflow
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > tol * max(1.0, capf.max(initial=0.0))):
            return False
        value = net[s]
        if abs(net[t] + value) > tol * max(1.0, capf.max(initial=0.0)):
            return False
        opt_value, opt_cost = _opt(cap, cost, s, t)
        if abs(value - opt_value) > 1e-6 * max(1.0, abs(opt_value)):
            return False
        c = float(np.sum(f * cost.astype(np.float64)))
        return bool(c <= opt_cost + 1e-6 * max(1.0, abs(opt_cost)))
    except Exception:
        return False
