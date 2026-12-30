import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        source = int(problem["s"])
        sink = int(problem["t"])
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape:
            return False
        n = capacity.shape[0]
        if source < 0 or source >= n or sink < 0 or sink >= n:
            return False
        if not (np.all(np.isfinite(capacity)) and np.all(np.isfinite(cost))):
            return False

        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False

        scale = max(1.0, float(np.sum(np.abs(capacity))), float(np.sum(np.abs(flow))))
        tolerance = 1e-6 * scale
        if np.any(flow < -tolerance) or np.any(flow > capacity + tolerance):
            return False
        if np.any(np.abs(flow[capacity == 0.0]) > tolerance):
            return False

        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=float(capacity[i, j]), weight=float(cost[i, j]))

        if source == sink:
            return float(np.sum(np.abs(flow))) <= tolerance

        maximum = float(nx.maximum_flow_value(graph, source, sink))
        value = float(flow[source, :].sum() - flow[:, source].sum())
        if abs(value - maximum) > tolerance:
            return False

        net = flow.sum(axis=1) - flow.sum(axis=0)
        for node in range(n):
            if node == source:
                if abs(net[node] - value) > tolerance:
                    return False
            elif node == sink:
                if abs(net[node] + value) > tolerance:
                    return False
            elif abs(net[node]) > tolerance:
                return False

        reference_flow = nx.max_flow_min_cost(graph, source, sink)
        reference_cost = float(nx.cost_of_flow(graph, reference_flow))
        achieved_cost = float(np.sum(cost * flow))
        if achieved_cost > reference_cost + 1e-6 * max(1.0, abs(reference_cost)):
            return False
        return True
    except Exception:
        return False
