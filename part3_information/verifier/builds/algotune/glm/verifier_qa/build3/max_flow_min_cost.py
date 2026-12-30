import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacities = np.asarray(problem["capacity"], dtype=float)
        costs = np.asarray(problem["cost"], dtype=float)
        source = int(problem["s"])
        sink = int(problem["t"])
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        flow = np.asarray(solution, dtype=float)
        n = len(capacities)
        if capacities.shape != (n, n) or costs.shape != (n, n) or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)):
            return False
        if np.any(flow < -1e-5) or np.any(flow > capacities + 1e-5):
            return False
        if np.any(np.diag(flow) > 1e-5):
            return False
        balance = flow.sum(axis=0) - flow.sum(axis=1)
        if np.any(np.abs(balance) > 1e-5):
            balance[source] -= balance[source]
            balance[sink] -= balance[sink]
        if np.any(np.abs(balance) > 1e-5):
            return False
        total_flow = float(flow.sum(axis=1)[source])
        if abs(float(flow.sum(axis=0)[sink]) - total_flow) > 1e-5:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacities[i, j] > 0:
                    graph.add_edge(i, j, capacity=float(capacities[i, j]), cost=float(costs[i, j]))
        max_flow_value = float(nx.maximum_flow_value(graph, source, sink))
        min_cost = float(nx.cost_of_flow(graph, nx.max_flow_min_cost(graph, source, sink), weight="cost"))
        answer_cost = float(np.sum(flow * costs))
        return total_flow >= max_flow_value - 1e-5 and answer_cost <= min_cost + 1e-5
    except Exception:
        return False
