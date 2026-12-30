import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape or flow.shape != capacity.shape:
            return False
        if not all(np.all(np.isfinite(value)) for value in (capacity, cost, flow)):
            return False
        if np.any(flow < -1e-7) or np.any(flow > capacity + 1e-7) or np.any(flow[capacity == 0] != 0):
            return False
        source, sink = int(problem["s"]), int(problem["t"])
        balance = np.sum(flow, axis=1) - np.sum(flow, axis=0)
        for node in range(len(capacity)):
            if node not in (source, sink) and abs(balance[node]) > 1e-6:
                return False
        value = balance[source]
        if value < -1e-7 or abs(value + balance[sink]) > 1e-6:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(len(capacity)))
        for first in range(len(capacity)):
            for second in range(len(capacity)):
                if capacity[first, second] > 0:
                    graph.add_edge(first, second, capacity=int(capacity[first, second]), cost=int(cost[first, second]))
        reference = nx.max_flow_min_cost(graph, source, sink)
        reference_value = sum(reference[source].values()) - sum(reference[node].get(source, 0) for node in reference)
        reference_cost = nx.cost_of_flow(graph, reference, weight="cost")
        candidate_cost = float(np.sum(cost * flow))
        return bool(np.isclose(value, reference_value, rtol=1e-7, atol=1e-6) and
                    np.isclose(candidate_cost, reference_cost, rtol=1e-7, atol=1e-6))
    except BaseException:
        return False
