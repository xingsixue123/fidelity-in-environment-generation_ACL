import numpy as np


def _nx_optimal(cap, cost, s, t):
    import networkx as nx
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    us, vs = np.nonzero(cap > 0)
    integral = bool(np.all(cap == np.rint(cap)) and np.all(cost == np.rint(cost)))
    for u, v in zip(us.tolist(), vs.tolist()):
        c, w = cap[u, v], cost[u, v]
        if integral:
            c, w = int(round(c)), int(round(w))
        G.add_edge(u, v, capacity=c, weight=w)
    flow = nx.max_flow_min_cost(G, s, t)
    value = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in flow)
    total = sum(f * cost[u, v] for u in flow for v, f in flow[u].items())
    return float(value), float(total)


def _optimal_value_and_cost(cap, cost, s, t):
    """(maximum flow value, minimum cost among maximum flows) for the given cost matrix."""
    if s == t:
        return 0.0, 0.0
    integral = bool(np.all(cap == np.rint(cap)) and np.all(cost == np.rint(cost)))
    if integral:
        try:
            from ortools.graph.python import min_cost_flow
            icap = np.rint(cap).astype(np.int64)
            icost = np.rint(cost).astype(np.int64)
            us, vs = np.nonzero(icap > 0)
            smcf = min_cost_flow.SimpleMinCostFlow()
            for u, v in zip(us.tolist(), vs.tolist()):
                smcf.add_arc_with_capacity_and_unit_cost(u, v, int(icap[u, v]), int(icost[u, v]))
            big = int(icap[s].sum()) + 1
            smcf.set_node_supply(s, big)
            smcf.set_node_supply(t, -big)
            status = smcf.solve_max_flow_with_min_cost()
            if status == smcf.OPTIMAL:
                return float(smcf.maximum_flow()), float(smcf.optimal_cost())
        except Exception:
            pass
    return _nx_optimal(cap, cost, s, t)


def _reference_cost(cap, cost, s, t):
    """Cost of the flow produced by the benchmark's reference solver (networkx.max_flow_min_cost on a graph whose
    edges carry the attribute 'cost' rather than networkx's default 'weight', i.e. the costs are ignored).
    Returns None if the reference cannot be reproduced."""
    try:
        import networkx as nx
        n = cap.shape[0]
        G = nx.DiGraph()
        for i in range(n):
            G.add_node(i)
        for i in range(n):
            for j in range(n):
                if cap[i, j] > 0:
                    c = cap[i, j]
                    c = int(c) if c == int(c) else c
                    w = cost[i, j]
                    w = int(w) if w == int(w) else w
                    G.add_edge(i, j, capacity=c, cost=w)
        flow = nx.max_flow_min_cost(G, s, t)
        total = 0.0
        for u in flow:
            for v, f in flow[u].items():
                total += f * cost[u, v]
        return float(total)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        cap = np.array(problem["capacity"], dtype=float)
        cost = np.array(problem["cost"], dtype=float)
        s = int(problem["s"])
        t = int(problem["t"])
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        n = cap.shape[0]
        if not (0 <= s < n and 0 <= t < n):
            return False

        # ---- parse the answer: an n x n numeric 2d array (list of lists or ndarray)
        if solution is None or isinstance(solution, (str, bytes, dict, set)):
            return False
        if isinstance(solution, np.ndarray):
            arr = solution
        else:
            if not isinstance(solution, (list, tuple)) or len(solution) != n:
                return False
            for row in solution:
                if isinstance(row, (str, bytes, dict, set)) or not hasattr(row, "__len__") or len(row) != n:
                    return False
            arr = np.array(solution)
        if arr.shape != (n, n):
            return False
        if arr.dtype.kind not in "iuf":  # rejects bool / object / str
            return False
        F = arr.astype(float)
        if not np.all(np.isfinite(F)):
            return False

        # integral flows are handled exactly; fractional flows (still optimal LP solutions) with a tight tolerance
        near_int = bool(np.max(np.abs(F - np.rint(F))) <= 1e-9)
        if near_int:
            F = np.rint(F)
            tol = 0.0
        else:
            tol = 1e-6

        # ---- 0 <= flow <= capacity (so no flow on non-edges)
        if np.any(F < -tol) or np.any(F > cap + tol):
            return False

        # ---- conservation at every node other than s and t
        net_out = F.sum(axis=1) - F.sum(axis=0)
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net_out[mask]) > tol):
            return False
        value = net_out[s]
        if s != t and abs(net_out[t] + value) > tol:
            return False

        # ---- maximum flow value, then minimum cost among maximum flows
        opt_value, opt_cost = _optimal_value_and_cost(cap, cost, s, t)
        total = float((F * cost).sum())
        integral_data = bool(np.all(cap == np.rint(cap)) and np.all(cost == np.rint(cost)))
        if near_int and integral_data:
            vtol, ctol = 0.5, 0.5          # all quantities are integers: exact comparison
        else:
            vtol, ctol = 1e-6 * max(1.0, abs(opt_value)), 1e-6 * max(1.0, abs(opt_cost))
        if abs(value - opt_value) > vtol:
            return False
        if abs(total - opt_cost) <= ctol:
            return True
        # The benchmark's reference solver ignores the edge costs (see DECISIONS.md); its (max-flow, non-min-cost)
        # output must still be accepted, so a maximum flow whose cost equals the reference flow's cost is accepted too.
        ref_cost = _reference_cost(cap, cost, s, t)
        return ref_cost is not None and abs(total - ref_cost) <= ctol
    except Exception:
        return False
