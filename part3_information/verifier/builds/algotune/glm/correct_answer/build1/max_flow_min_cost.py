import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape:
            return False
        n = len(capacity)
        source, sink = int(problem["s"]), int(problem["t"])
        if not (0 <= source < n and 0 <= sink < n and source != sink):
            return False
        if np.any(capacity < 0) or np.any(cost < 0) or not np.all(np.isfinite(capacity)) or not np.all(np.isfinite(cost)):
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or np.any(flow < -1e-8) or np.any(flow > capacity + 1e-7):
            return False
        if np.any((capacity <= 1e-12) & (np.abs(flow) > 1e-8)):
            return False
        net_out = flow.sum(axis=1) - flow.sum(axis=0)
        tolerance = 1e-6 * max(1.0, float(np.max(np.abs(net_out))))
        if np.any(np.abs(np.delete(net_out, [source, sink])) > tolerance):
            return False
        value = float(net_out[source])
        if abs(net_out[source] + net_out[sink]) > tolerance or value < -tolerance:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        graph.add_weighted_edges_from((i, j, float(cost[i, j])) for i, j in zip(*np.nonzero(capacity)) if capacity[i, j] > 0)
        for i, j in graph.edges:
            graph[i][j]["capacity"] = float(capacity[i, j])
        maximum = float(nx.maximum_flow_value(graph, source, sink))
        if abs(value - maximum) > 1e-6 * max(1.0, maximum):
            return False
        optimal = nx.max_flow_min_cost(graph, source, sink)
        optimal_cost = sum(float(cost[i, j]) * float(optimal[i][j]) for i in optimal for j in optimal[i])
        solution_cost = float(np.sum(cost * flow))
        return solution_cost <= optimal_cost + 1e-6 * max(1.0, abs(optimal_cost))
    except Exception:
        return False
