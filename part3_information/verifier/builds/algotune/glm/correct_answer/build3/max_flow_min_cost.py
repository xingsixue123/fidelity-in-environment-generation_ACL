import math
import numbers

import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        source = int(problem["s"])
        sink = int(problem["t"])
        flow = np.asarray(solution, dtype=float)
    except Exception:
        return False

    try:
        if capacity.ndim != 2 or capacity.shape != cost.shape or flow.shape != capacity.shape:
            return False
        n = len(capacity)
        if source < 0 or sink < 0 or source >= n or sink >= n or source == sink:
            return False
        if not (np.isfinite(capacity).all() and np.isfinite(cost).all() and np.isfinite(flow).all()):
            return False
        if np.any(capacity < -1e-10) or np.any(cost < -1e-10) or np.any(flow < -1e-10):
            return False
        edges = capacity > 1e-12
        if np.any(np.abs(flow[~edges]) > 1e-8):
            return False
        if np.any(flow > capacity + 1e-7 * (1.0 + capacity)):
            return False

        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i, j in np.argwhere(edges):
            graph.add_edge(int(i), int(j), capacity=float(capacity[i, j]), weight=float(cost[i, j]))
        maximum = nx.maximum_flow_value(graph, source, sink)
        scale = max(1.0, maximum)
        net_flow = flow.sum(axis=1) - flow.sum(axis=0)
        if abs(net_flow[source] - maximum) > 1e-6 * scale or abs(net_flow[sink] + maximum) > 1e-6 * scale:
            return False
        intermediate = np.ones(n, dtype=bool)
        intermediate[source] = False
        intermediate[sink] = False
        if np.any(np.abs(net_flow[intermediate]) > 1e-6 * scale):
            return False
        minimum_cost_graph = nx.max_flow_min_cost(graph, source, sink)
        optimal_cost = sum(minimum_cost_graph[u][v] * cost[u, v] for u, v in graph.edges())
        solution_cost = float(np.sum(flow * cost))
        tolerance = 1e-6 * (1.0 + abs(optimal_cost))
        return solution_cost <= optimal_cost + tolerance
    except Exception:
        return False
