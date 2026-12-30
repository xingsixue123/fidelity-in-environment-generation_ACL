import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        s = int(problem["s"])
        t = int(problem["t"])
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        n = cap.shape[0]
        if s < 0 or s >= n or t < 0 or t >= n or s == t:
            return False
        if not (np.all(np.isfinite(cap)) and np.all(np.isfinite(cost))):
            return False
        F = np.asarray(solution, dtype=float)
        if F.shape != (n, n) or not np.all(np.isfinite(F)):
            return False

        # Non-negative integral flows within capacities.
        if np.any(F < -1e-9):
            return False
        if np.max(np.abs(F - np.round(F))) > 1e-6:
            return False
        F = np.round(F)
        if np.any(F > cap + 1e-6):
            return False
        if np.any((cap <= 0) & (F > 1e-6)):
            return False

        # Conservation at all nodes except source/sink.
        net = F.sum(axis=1) - F.sum(axis=0)
        for v in range(n):
            if v != s and v != t and abs(net[v]) > 1e-6:
                return False
        value = float(net[s])
        if value < -1e-6:
            return False

        # Build the graph exactly as the reference solver does.
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i, j] > 0:
                    G.add_edge(i, j, capacity=float(cap[i, j]), cost=float(cost[i, j]))
        try:
            max_val = float(nx.maximum_flow_value(G, s, t))
        except Exception:
            return False
        if abs(value - max_val) > 1e-6:
            return False

        try:
            flow = nx.max_flow_min_cost(G, s, t)
        except Exception:
            return False
        opt_cost = 0.0
        for u in flow:
            for v, f in flow[u].items():
                opt_cost += float(G[u][v]["cost"]) * float(f)
        sol_cost = float(np.sum(cost * F))
        return bool(abs(sol_cost - opt_cost) <= 1e-6 * max(1.0, abs(opt_cost)))
    except Exception:
        return False
