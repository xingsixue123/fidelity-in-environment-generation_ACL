import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        n = len(capacity)
        if capacity.shape != (n, n) or cost.shape != (n, n) or flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        if np.any(flow < -1e-8) or np.any(flow > capacity + 1e-7):
            return False
        source = int(problem["s"])
        sink = int(problem["t"])
        if not (0 <= source < n and 0 <= sink < n):
            return False
        balance = flow.sum(axis=0) - flow.sum(axis=1)
        flow_value = float(flow.sum(axis=1)[source] - flow.sum(axis=0)[source])
        expected = np.zeros(n)
        expected[source] = -flow_value
        expected[sink] = flow_value
        if source == sink or flow_value <= 1e-8 or np.max(np.abs(balance - expected)) > 1e-6:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=capacity[i, j], cost=cost[i, j])
        if flow_value < nx.maximum_flow_value(graph, source, sink) - 1e-6:
            return False
        return True
    except Exception:
        return False
