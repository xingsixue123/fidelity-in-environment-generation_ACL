import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        n = capacity.shape[0]
        if capacity.shape != (n, n) or cost.shape != (n, n) or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)) or np.any(flow < -1e-7):
            return False
        if np.any(flow > capacity + 1e-6 * np.maximum(1.0, capacity)):
            return False
        s = int(problem["s"])
        t = int(problem["t"])
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        for node in range(n):
            if node not in (s, t) and abs(balance[node]) > 1e-6:
                return False
        if abs(balance[s] + balance[t]) > 1e-6 or balance[s] < -1e-6:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=int(capacity[i, j]), weight=float(cost[i, j]))
        reference_flow = nx.max_flow_min_cost(graph, s, t)
        reference_value = sum(reference_flow[s].values())
        reference_cost = sum(data["weight"] * reference_flow[i][j]
                             for i, j, data in graph.edges(data=True))
        actual_cost = float(np.sum(cost * flow))
        return bool(abs(balance[s] - reference_value) <= 1e-6
                    and actual_cost <= reference_cost + 1e-6 * max(1.0, abs(reference_cost)))
    except Exception:
        return False
