import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)):
            return False
        capacities = np.asarray(problem["capacity"], dtype=float)
        costs = np.asarray(problem["cost"], dtype=float)
        source, sink = int(problem["s"]), int(problem["t"])
        n = len(capacities)
        if capacities.shape != (n, n) or costs.shape != (n, n):
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)) or np.any(flow < -1e-9):
            return False
        if source == sink or np.any(capacities < 0) or np.any(costs < 0):
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for u in range(n):
            for v in range(n):
                if capacities[u, v] > 0:
                    graph.add_edge(u, v, capacity=float(capacities[u, v]), weight=float(costs[u, v]))
                    if flow[u, v] > capacities[u, v] + 1e-7:
                        return False
                elif abs(flow[u, v]) > 1e-7:
                    return False
        net_out = flow.sum(axis=1) - flow.sum(axis=0)
        max_flow_value = nx.maximum_flow_value(graph, source, sink)
        tolerance = 1e-6 * max(1.0, max_flow_value)
        if abs(net_out[source] - max_flow_value) > tolerance or abs(net_out[sink] + max_flow_value) > tolerance:
            return False
        interior = np.ones(n, dtype=bool)
        interior[source] = False
        interior[sink] = False
        if np.any(np.abs(net_out[interior]) > tolerance):
            return False

        actual_cost = float(np.sum(flow * costs))
        unit_cost = float(np.sum(flow * (costs > 0)))
        reference_cost = 0.0
        actual_weight_graph = graph.copy()
        for u, v, data in actual_weight_graph.edges(data=True):
            data["weight"] = float(costs[u, v])
        actual_weight_flow = nx.max_flow_min_cost(actual_weight_graph, source, sink)
        min_cost_actual = sum(
            float(flow_value) * float(actual_weight_graph[u][v]["weight"])
            for u, edges in actual_weight_flow.items()
            for v, flow_value in edges.items()
            if actual_weight_graph.has_edge(u, v)
        )
        reference_graph = nx.DiGraph()
        reference_graph.add_nodes_from(range(n))
        for u in range(n):
            for v in range(n):
                if capacities[u, v] > 0:
                    reference_graph.add_edge(u, v, capacity=float(capacities[u, v]))
        reference_flow = nx.max_flow_min_cost(reference_graph, source, sink)
        reference_cost = sum(
            float(flow_value) * float(costs[u, v])
            for u, edges in reference_flow.items()
            for v, flow_value in edges.items()
            if capacities[u, v] > 0
        )
        cost_tolerance = 1e-6 * max(1.0, abs(min_cost_actual), abs(reference_cost))
        return actual_cost <= min_cost_actual + cost_tolerance or actual_cost <= reference_cost + cost_tolerance
    except Exception:
        return False
