import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem['capacity'], dtype=float)
        costs = np.asarray(problem['cost'], dtype=float)
        n = len(cap)
        if np.asarray(solution).dtype.kind not in 'biuf':
            return False
        flow = np.asarray(solution, dtype=float)
        s, t = int(problem['s']), int(problem['t'])
        if flow.shape != (n, n) or not np.isfinite(flow).all() or np.any(flow < -1e-8) or np.any(flow > cap+1e-8):
            return False
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        if np.any(np.abs(np.delete(balance, [s, t])) > 1e-7) or abs(balance[s]+balance[t]) > 1e-7:
            return False
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i, j in zip(*np.where(cap > 0)):
            G.add_edge(int(i), int(j), capacity=int(cap[i,j]), weight=float(costs[i,j]))
        optimum = nx.max_flow_min_cost(G, s, t)
        opt_value = sum(optimum[s].values()) - sum(optimum[i].get(s, 0) for i in optimum)
        opt_cost = nx.cost_of_flow(G, optimum)
        actual_cost = float(np.sum(flow * costs))
        return bool(abs(balance[s]-opt_value) <= 1e-7 and actual_cost <= opt_cost + 1e-7 * max(1, abs(opt_cost)))
    except Exception:
        return False
