import numpy as np


def _opt_value_and_cost(cap, cost, s, t):
    """Return (max flow value, min cost among maximum flows) for integer capacities / costs."""
    n = cap.shape[0]
    capi = np.rint(cap).astype(np.int64)
    costi = np.rint(cost).astype(np.int64)
    try:
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import maximum_flow
        F = int(maximum_flow(csr_matrix(capi.astype(np.int32)), s, t).flow_value)
        from ortools.graph.python import min_cost_flow
        smcf = min_cost_flow.SimpleMinCostFlow()
        us, vs = np.nonzero(capi > 0)
        if len(us):
            smcf.add_arcs_with_capacity_and_unit_cost(
                us.astype(np.int32), vs.astype(np.int32), capi[us, vs], costi[us, vs])
        if F > 0:
            smcf.set_node_supply(s, F)
            smcf.set_node_supply(t, -F)
            if smcf.solve() != smcf.OPTIMAL:
                raise RuntimeError("mcf not optimal")
            return F, int(smcf.optimal_cost())
        return 0, 0
    except Exception:
        import networkx as nx
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        us, vs = np.nonzero(capi > 0)
        for u, v in zip(us.tolist(), vs.tolist()):
            G.add_edge(u, v, capacity=int(capi[u, v]), weight=int(costi[u, v]))
        flow = nx.max_flow_min_cost(G, s, t, capacity='capacity', weight='weight')
        val = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in flow)
        c = sum(flow[u][v] * costi[u, v] for u in flow for v in flow[u])
        return int(val), int(c)


def _reference_cost(cap, cost, s, t):
    """Cost of the benchmark reference output (nx.max_flow_min_cost on graph whose edge attribute is 'cost', i.e. the
    networkx 'weight' is NOT set, so the reference returns an arbitrary maximum flow).  The owner's validator passes
    this output, so a maximum flow with exactly this cost is accepted as well."""
    import networkx as nx
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    us, vs = np.nonzero(cap > 0)
    for u, v in zip(us.tolist(), vs.tolist()):
        G.add_edge(u, v, capacity=cap[u, v], cost=cost[u, v])
    flow = nx.max_flow_min_cost(G, s, t)
    tot = 0.0
    for u in flow:
        for v, f in flow[u].items():
            tot += f * cost[u, v]
    return float(tot)


def is_solution(problem, solution) -> bool:
    try:
        cap = np.array(problem["capacity"], dtype=np.float64)
        cost = np.array(problem["cost"], dtype=np.float64)
        s = int(problem["s"])
        t = int(problem["t"])
        n = cap.shape[0]
        if cap.ndim != 2 or cap.shape != (n, n) or cost.shape != (n, n):
            return False
        if not (0 <= s < n and 0 <= t < n) or s == t:
            return False

        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        Fm = np.asarray(solution)
        if Fm.dtype.kind not in "iuf":
            return False
        if Fm.shape != (n, n):
            return False
        Fm = Fm.astype(np.float64)
        if not np.all(np.isfinite(Fm)):
            return False

        # integral flows are checked exactly; fractional flows with a small tolerance
        R = np.rint(Fm)
        if np.max(np.abs(Fm - R)) <= 1e-6:
            Fm = R
            eps = 0.0
        else:
            eps = 1e-6
        if np.any(Fm < -eps):
            return False
        if np.any(Fm > cap + eps):  # also forces zero flow on non-edges
            return False
        Fm = np.clip(Fm, 0.0, cap)

        net = Fm.sum(axis=1) - Fm.sum(axis=0)  # outflow - inflow
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > max(eps, 0.0) * 1.0 + (1e-9 if eps else 0.0)):
            return False
        value = net[s]
        if abs(value + net[t]) > (1e-6 if eps else 0.0):
            return False

        opt_val, opt_cost = _opt_value_and_cost(cap, cost, s, t)
        if eps == 0.0:
            if int(round(value)) != opt_val:
                return False
            tol = 1e-9 * max(1.0, abs(opt_cost))
        else:
            if abs(value - opt_val) > 1e-6 * max(1.0, opt_val):
                return False
            tol = 1e-6 * max(1.0, abs(opt_cost))
        c = float(np.sum(Fm * cost))
        if c <= opt_cost + tol:
            return True
        # not a minimum-cost flow: only accept it if it equals the (cost-blind) benchmark reference's cost
        try:
            ref_c = _reference_cost(cap, cost, s, t)
        except Exception:
            return False
        return bool(abs(c - ref_c) <= tol)
    except Exception:
        return False
