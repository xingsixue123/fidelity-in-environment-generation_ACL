"""Validator for max_flow_min_cost.

Solution: n x n matrix of flows (lists or array; integer or fractional values).  Checks: finite; 0 <= flow <= capacity
on every pair (so no flow on non-edges), tolerance 1e-6; conservation at every node other than s and t (tolerance
1e-6); net outflow of s equals the maximum flow value (computed exactly with OR-Tools max-flow); and the total cost
sum(cost * flow) is not above the cost of the benchmark reference flow (+1e-6 relative).
NOTE: the reference calls networkx.max_flow_min_cost on edges whose cost is stored under "cost" while networkx reads
"weight", so the reference flow is a maximum flow that is NOT cost-minimised.  The owner accepts the reference output,
so the cost bar is the reference flow's cost (replicated exactly here); true min-cost max flows are of course accepted.
"""
import numpy as np

_TOL = 1e-6


def _optimum(cap, cost, s, t):
    n = cap.shape[0]
    integral = np.all(cap == np.round(cap)) and np.all(cost == np.round(cost))
    if integral:
        try:
            from ortools.graph.python import max_flow, min_cost_flow
            ii, jj = np.nonzero(cap > 0)
            mf = max_flow.SimpleMaxFlow()
            for i, j in zip(ii.tolist(), jj.tolist()):
                mf.add_arc_with_capacity(i, j, int(cap[i, j]))
            if s == t:
                return 0.0, 0.0
            if len(ii) == 0:
                return 0.0, 0.0
            st = mf.solve(s, t)
            if st != mf.OPTIMAL:
                raise RuntimeError("maxflow")
            F = int(mf.optimal_flow())
            if F == 0:
                return 0.0, 0.0
            mcf = min_cost_flow.SimpleMinCostFlow()
            for i, j in zip(ii.tolist(), jj.tolist()):
                mcf.add_arc_with_capacity_and_unit_cost(i, j, int(cap[i, j]), int(cost[i, j]))
            for v in range(n):
                mcf.set_node_supply(v, 0)
            mcf.set_node_supply(s, F)
            mcf.set_node_supply(t, -F)
            st = mcf.solve()
            if st != mcf.OPTIMAL:
                raise RuntimeError("mcf")
            return float(F), float(mcf.optimal_cost())
        except Exception:
            pass
    import networkx as nx
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap > 0)):
        G.add_edge(int(i), int(j), capacity=cap[i, j], weight=cost[i, j])
    flow = nx.max_flow_min_cost(G, s, t)
    F = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in G.predecessors(s))
    C = nx.cost_of_flow(G, flow)
    return float(F), float(C)


def _reference_cost(problem, cost):
    """Exact replica of the benchmark reference (networkx max_flow_min_cost with default weight attribute)."""
    import networkx as nx
    capacity = problem["capacity"]
    n = len(capacity)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if capacity[i][j] > 0:
                G.add_edge(i, j, capacity=capacity[i][j], cost=problem["cost"][i][j])
    flow = nx.max_flow_min_cost(G, problem["s"], problem["t"])
    total = 0.0
    for i in flow:
        for j, v in flow[i].items():
            total += float(cost[i, j]) * float(v)
    return total


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=float)
    cost = np.asarray(problem["cost"], dtype=float)
    s = int(problem["s"])
    t = int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    f = np.asarray(solution)
    if f.dtype == object or f.dtype.kind not in "iuf":
        return False
    f = f.astype(float)
    if f.shape != (n, n) or not np.all(np.isfinite(f)):
        return False
    if np.any(f < -_TOL) or np.any(f > cap + _TOL):
        return False
    net = f.sum(axis=1) - f.sum(axis=0)          # outflow - inflow
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    scale = max(1.0, float(cap.max()) if n else 1.0)
    if np.any(np.abs(net[mask]) > _TOL * scale):
        return False
    F_ref, C_ref = _optimum(cap, cost, s, t)
    value = float(net[s]) if s != t else 0.0
    if abs(value - F_ref) > _TOL * max(1.0, abs(F_ref)):
        return False
    total_cost = float(np.sum(cost * f))
    try:
        bar = max(C_ref, _reference_cost(problem, cost))
    except Exception:
        bar = C_ref
    return total_cost <= bar + _TOL * max(1.0, abs(bar))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
