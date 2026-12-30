import numpy as np

# NOTE (see DECISIONS.md): the reference solve() builds its networkx graph with the edge attribute 'cost' while
# nx.max_flow_min_cost reads 'weight', so the reference returns *some* maximum flow whose cost is not minimal.
# The reference output must be accepted, and true minimum-cost maximum flows must be accepted too, so a candidate is
# accepted iff it is a feasible maximum flow whose cost does not exceed the cost of the reference flow.


def _reference(cap, cost, s, t):
    """(max flow value, cost of the reference solve() flow), using exactly the construction of the task module."""
    import networkx as nx
    n = len(cap)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if cap[i][j] > 0:
                G.add_edge(i, j, capacity=cap[i][j], cost=cost[i][j])
    flow = nx.max_flow_min_cost(G, s, t)
    value = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in flow)
    total = 0
    for u, d in flow.items():
        for v, f in d.items():
            total += f * cost[u][v]
    return value, total


def _true_max_flow_value(cap, s, t):
    import networkx as nx
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    ii, jj = np.nonzero(cap > 0)
    for i, j in zip(ii.tolist(), jj.tolist()):
        G.add_edge(i, j, capacity=cap[i, j].item())
    return nx.maximum_flow_value(G, s, t)


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem["capacity"])
        cost = np.asarray(problem["cost"])
        s = int(problem["s"])
        t = int(problem["t"])
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        n = cap.shape[0]
        if not (0 <= s < n and 0 <= t < n) or s == t:
            return False

        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiu" or a.shape != (n, n):
            return False
        F = a.astype(np.float64)
        if not np.all(np.isfinite(F)):
            return False
        capf = cap.astype(np.float64)
        costf = cost.astype(np.float64)

        tol = 1e-7
        if np.any(F < -tol) or np.any(F > capf + tol):
            return False
        F = np.clip(F, 0.0, None)
        Fr = np.round(F)
        integral = bool(np.max(np.abs(F - Fr)) <= tol)
        if integral:
            F = Fr

        # flow conservation at every node except s and t
        net = F.sum(axis=1) - F.sum(axis=0)  # outflow - inflow
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if n > 2 and np.max(np.abs(net[mask])) > 1e-6:
            return False
        value = float(net[s])
        if abs(value + float(net[t])) > 1e-6:
            return False

        # maximum flow value
        max_value = _true_max_flow_value(cap, s, t)
        if abs(value - max_value) > 1e-6 * max(1.0, abs(max_value)):
            return False

        # cost not above the reference's
        _, ref_cost = _reference(cap.tolist(), cost.tolist(), s, t)
        c = float((F * costf).sum())
        return bool(c <= ref_cost + 1e-6 * max(1.0, abs(ref_cost)))
    except Exception:
        return False
