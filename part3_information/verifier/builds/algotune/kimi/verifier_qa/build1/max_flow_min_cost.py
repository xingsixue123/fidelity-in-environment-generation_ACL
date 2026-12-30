import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        n = capacity.shape[0]
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        flow = np.asarray(solution, dtype=float)
        if capacity.shape != (n, n) or cost.shape != (n, n) or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)) or np.any(flow < -1e-5):
            return False
        if np.any(flow > capacity + 1e-5) or np.any(np.abs(np.diag(flow)) > 1e-5):
            return False
        for i in range(n):
            for j in range(i + 1, n):
                if flow[i, j] > 1e-5 and flow[j, i] > 1e-5:
                    return False
        source = int(problem["s"])
        sink = int(problem["t"])
        net = np.sum(flow, axis=1) - np.sum(flow, axis=0)
        for node in range(n):
            if node != source and node != sink and abs(float(net[node])) > 1e-5:
                return False
        if abs(float(net[source] + net[sink])) > 1e-5:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=problem["capacity"][i][j], cost=problem["cost"][i][j])
        maximum = float(nx.maximum_flow_value(graph, source, sink))
        reference_flow = nx.max_flow_min_cost(graph, source, sink)
        reference_cost = 0.0
        for u, outgoing in reference_flow.items():
            for v, value in outgoing.items():
                reference_cost += float(value * cost[u, v])
        total_flow = float(net[source])
        actual_cost = float(np.sum(flow * cost))
        return bool(total_flow >= maximum - 1e-5 and actual_cost <= reference_cost + 1e-5)
    except Exception:
        return False
