import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        n = cap.shape[0]
        s = int(problem['s'])
        t = int(problem['t'])
        if not (0 <= s < n and 0 <= t < n and s != t):
            return False
        F = np.asarray(solution, dtype=float)
        if F.shape != (n, n) or not np.all(np.isfinite(F)):
            return False

        scale = max(1.0, float(np.max(np.abs(cap))))
        if np.any(F < -1e-9):
            return False
        if np.any(F > cap + 1e-6 * scale):
            return False
        mask0 = cap <= 0
        if np.any(np.abs(F[mask0]) > 1e-9):
            return False

        bal = F.sum(axis=1) - F.sum(axis=0)
        for v in range(n):
            if v == s or v == t:
                continue
            if abs(bal[v]) > 1e-6 * scale:
                return False
        net = bal[s]
        if net < -1e-9 or abs(net + bal[t]) > 1e-6 * scale:
            return False

        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i, j] > 0:
                    G.add_edge(i, j, capacity=cap[i, j], cost=cost[i, j])
        if not nx.has_path(G, s, t):
            return net <= 1e-6 * scale

        # The reference solver builds edges with a 'cost' attribute while
        # networkx's default weight key is 'weight'.  Reproduce the reference
        # behaviour, but also accept genuinely min-cost flows (which are never
        # more expensive than the reference flow in the true cost metric).
        ref_flow = nx.max_flow_min_cost(G, s, t)
        ref_net = sum(ref_flow.get(s, {}).values()) - sum(ref_flow.get(u, {}).get(s, 0) for u in G)
        ref_cost = sum(float(cost[i, j]) * float(ref_flow.get(i, {}).get(j, 0))
                       for i in range(n) for j in range(n))

        if abs(net - ref_net) > 1e-6 * (1.0 + abs(ref_net)):
            return False
        cand_cost = float(np.sum(cost * F))
        return cand_cost <= ref_cost + 1e-6 * (1.0 + abs(ref_cost))
    except Exception:
        return False
