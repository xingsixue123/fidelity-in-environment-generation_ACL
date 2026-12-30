import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        n = capacity.shape[0]
        source, sink = int(problem["s"]), int(problem["t"])
        if capacity.shape != (n, n) or cost.shape != (n, n) or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)) or np.any(flow < -1e-8) or np.any(flow > capacity + 1e-7):
            return False
        balance = np.sum(flow, axis=1) - np.sum(flow, axis=0)
        internal = [node for node in range(n) if node not in (source, sink)]
        if np.any(np.abs(balance[internal]) > 1e-6):
            return False
        value = float(balance[source])
        if value < -1e-8 or abs(value + balance[sink]) > 1e-6:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=int(capacity[i, j]), cost=int(cost[i, j]))
        reference = nx.max_flow_min_cost(graph, source, sink)
        reference_value = sum(reference[source].values()) - sum(row.get(source, 0) for row in reference.values())
        reference_cost = float(sum(graph[u][v]["cost"] * amount for u, row in reference.items() for v, amount in row.items()))
        candidate_cost = float(np.sum(cost * flow))
        if not np.isclose(value, reference_value, rtol=1e-7, atol=1e-7):
            return False
        return bool(np.isclose(candidate_cost, reference_cost, rtol=1e-7, atol=1e-7))
    except Exception:
        return False
