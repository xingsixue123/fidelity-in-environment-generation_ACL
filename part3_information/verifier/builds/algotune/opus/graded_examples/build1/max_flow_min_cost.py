"""Validator for max_flow_min_cost.

The answer is an n x n flow matrix (nested lists or array, finite numbers; fractional flows allowed).
Accept iff 0 <= f_ij <= capacity_ij (tol 1e-6), f_ij = 0 wherever capacity_ij = 0, flow is
conserved at every node other than s and t (tol 1e-6 * max(1, max capacity)), the net flow out of s
equals the maximum flow value (rel tol 1e-9), and the total cost sum f_ij * cost_ij is at most the
cost of the benchmark reference flow (+ 1e-9 relative). The reference (networkx.max_flow_min_cost
without weight="cost") ignores costs, so its flow is a max flow that is usually NOT of minimum cost;
the owner accepts it, hence its cost is the bar. Every true min-cost max flow is cheaper and passes.
"""
import numpy as np

_FEAS_TOL = 1e-6
_OPT_RTOL = 1e-9


def _reference_flow(cap, cost, s, t):
    """Max flow value and cost of the benchmark reference flow (networkx.max_flow_min_cost on the
    graph built exactly like the reference; note the reference passes no weight= argument, so it
    ignores the "cost" edge attribute and its flow is a maximum flow that is not necessarily of
    minimum cost)."""
    import networkx as nx

    n = cap.shape[0]
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    capl = cap.tolist()
    costl = cost.tolist()
    for i in range(n):
        for j in range(n):
            if capl[i][j] > 0:
                G.add_edge(i, j, capacity=capl[i][j], cost=costl[i][j])
    flow = nx.max_flow_min_cost(G, s, t)
    F = 0.0
    C = 0.0
    for i, nbrs in flow.items():
        for j, v in nbrs.items():
            if i == s:
                F += v
            if j == s:
                F -= v
            C += v * costl[i][j]
    return float(F), float(C)


def is_solution(problem, solution) -> bool:
    try:
        cap_raw = np.asarray(problem["capacity"])
        cost_raw = np.asarray(problem["cost"])
        s = int(problem["s"])
        t = int(problem["t"])
        n = cap_raw.shape[0]
        if cap_raw.shape != (n, n) or cost_raw.shape != (n, n):
            return False
        cap = cap_raw.astype(float)
        cost = cost_raw.astype(float)
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        try:
            f = np.asarray(solution)
        except Exception:
            return False
        if f.dtype.kind not in "iuf" or f.shape != (n, n):
            return False
        f = f.astype(float)
        if not np.all(np.isfinite(f)):
            return False
        scale = max(1.0, float(np.max(np.abs(cap))) if cap.size else 1.0)
        tol = _FEAS_TOL * scale
        if np.any(f < -tol) or np.any(f > cap + tol):
            return False
        if np.any(np.abs(f[cap <= 0]) > tol):
            return False
        net_out = f.sum(axis=1) - f.sum(axis=0)
        mask = np.ones(n, dtype=bool)
        mask[s] = False
        mask[t] = False
        if s == t:
            return False
        if np.any(np.abs(net_out[mask]) > tol * max(1.0, float(np.sqrt(n)))):
            return False
        value = float(net_out[s])
        if abs(net_out[t] + value) > tol * max(1.0, float(np.sqrt(n))):
            return False
        F, C = _reference_flow(cap_raw, cost_raw, s, t)
        if abs(value - F) > max(tol, _OPT_RTOL * max(1.0, abs(F))):
            return False
        total_cost = float(np.sum(f * cost))
        return bool(total_cost <= C + max(1e-6, _OPT_RTOL * max(1.0, abs(C))))
    except Exception:
        return False
