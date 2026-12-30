import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        flow = np.asarray(solution, dtype=float)
        n = len(capacity)
        s, t = int(problem['s']), int(problem['t'])
        if flow.shape != (n, n) or not np.isfinite(flow).all():
            return False
        if np.any(flow < -1e-7) or np.any(flow > capacity + 1e-7):
            return False
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        if np.any(abs(np.delete(balance, [s, t])) > 1e-7):
            return False
        if abs(balance[s] + balance[t]) > 1e-7 or balance[s] < -1e-7:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i, j in zip(*np.where(capacity > 0)):
            graph.add_edge(int(i), int(j), capacity=float(capacity[i, j]), weight=float(cost[i, j]))
        optimum = nx.max_flow_min_cost(graph, s, t)
        optimal_value = sum(optimum[s].values()) - sum(row.get(s, 0) for row in optimum.values())
        optimal_cost = nx.cost_of_flow(graph, optimum)
        actual_cost = float(np.sum(cost * flow))
        return bool(abs(balance[s] - optimal_value) <= 1e-6 * max(1, optimal_value)
                    and abs(actual_cost - optimal_cost) <= 1e-6 * max(1, abs(optimal_cost)))
    except BaseException:
        return False
