"""Validator for max_flow_min_cost.

solution = n x n array/list of flow values f[i][j]. Accepted iff
  * f is real, finite, n x n and 0 <= f[i][j] <= capacity[i][j] (1e-9 tolerance; so no flow on non-edges);
  * flow is conserved at every node except s and t (|inflow - outflow| <= 1e-7), and s has net outflow = t has net
    inflow = F (the flow value);
  * F equals the maximum s-t flow value (|F - F*| <= 1e-7 * max(1, F*));
  * total cost sum cost[i][j] * f[i][j] equals the minimum possible cost among maximum flows
    (|cost - C*| <= 1e-7 * max(1, C*)).
F*, C* come from networkx.max_flow_min_cost on the same graph construction as the reference. Fractional flows that
satisfy all of the above are accepted (integral flows are what the reference returns).
"""
import numpy as np


def _reference(cap, cost, s, t):
    import networkx as nx

    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    ii, jj = np.nonzero(cap > 0)
    for i, j in zip(ii.tolist(), jj.tolist()):
        c = cap[i, j]
        w = cost[i, j]
        G.add_edge(i, j, capacity=int(c) if float(c).is_integer() else float(c),
                   cost=int(w) if float(w).is_integer() else float(w))
    flow = nx.max_flow_min_cost(G, s, t)
    value = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in flow)
    total = 0.0
    for u in flow:
        for v, f in flow[u].items():
            total += f * cost[u, v]
    return float(value), float(total)


def is_solution(problem, solution):
    try:
        cap = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        s = int(problem["s"])
        t = int(problem["t"])
        n = cap.shape[0]
        if cap.ndim != 2 or cap.shape != (n, n) or cost.shape != (n, n) or not (0 <= s < n and 0 <= t < n) or s == t:
            return False
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        f = np.asarray(solution)
        if f.dtype == object or f.dtype.kind not in "fiu":
            return False
        f = f.astype(float)
        if f.shape != (n, n) or not np.all(np.isfinite(f)):
            return False
        if np.any(f < -1e-9) or np.any(f > cap + 1e-9):
            return False
        f = np.clip(f, 0.0, None)
        net = f.sum(axis=1) - f.sum(axis=0)  # outflow - inflow
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > 1e-7):
            return False
        value = float(net[s])
        if abs(value + float(net[t])) > 1e-7:
            return False
        fstar, cstar = _reference(cap, cost, s, t)
        if abs(value - fstar) > 1e-7 * max(1.0, fstar):
            return False
        total = float(np.sum(f * cost))
        return bool(abs(total - cstar) <= 1e-7 * max(1.0, abs(cstar)))
    except Exception:
        return False
