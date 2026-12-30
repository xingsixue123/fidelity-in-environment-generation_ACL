import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        n = capacity.shape[0]
        source = int(problem["s"])
        sink = int(problem["t"])
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape or flow.shape != capacity.shape:
            return False
        if not np.all(np.isfinite(flow)) or np.any(flow < -1e-8) or np.any(flow > capacity + 1e-8):
            return False
        flow = np.where(np.abs(flow) < 1e-10, 0.0, flow)
        net = flow.sum(axis=1) - flow.sum(axis=0)
        internal = [node for node in range(n) if node not in (source, sink)]
        if internal and np.max(np.abs(net[internal])) > 2e-7:
            return False
        value = float(net[source])
        if value < -1e-8 or abs(net[sink] + value) > 2e-7:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=int(capacity[i, j]), cost=int(cost[i, j]))
        reference = nx.max_flow_min_cost(graph, source, sink)
        reference_value = sum(reference[source].values()) - sum(reference[i].get(source, 0) for i in range(n))
        reference_cost = sum(data["cost"] * reference[i][j] for i, j, data in graph.edges(data=True))
        candidate_cost = float(np.sum(cost * flow))
        tolerance = 2e-7 * max(1.0, abs(reference_value), abs(reference_cost))
        return bool(abs(value - reference_value) <= tolerance and abs(candidate_cost - reference_cost) <= tolerance)
    except Exception:
        return False
