import networkx as nx
import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, (list, tuple)):
            return False
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        n = len(capacity)
        flows = np.asarray(solution, dtype=float)
        if capacity.shape != (n, n) or cost.shape != (n, n) or flows.shape != (n, n) or not np.isfinite(flows).all():
            return False
        if np.any(np.abs(flows * (capacity <= 1e-12)) > 1e-5):
            return False
        if np.any(flows > capacity + 1e-5) or np.any(np.diag(flows) > 1e-5):
            return False
        if np.any((flows > 1e-5) & (flows.T > 1e-5)):
            return False
        balance = flows.sum(axis=1) - flows.sum(axis=0)
        balance[problem["s"]] = 0.0
        balance[problem["t"]] = 0.0
        if np.any(np.abs(balance) > 1e-5):
            return False
        source_balance = flows[problem["s"]].sum() - flows[:, problem["s"]].sum()
        sink_balance = flows[:, problem["t"]].sum() - flows[problem["t"]].sum()
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=capacity[i, j], cost=cost[i, j])
        maximum = nx.maximum_flow_value(graph, problem["s"], problem["t"])
        reference_flow = nx.max_flow_min_cost(graph, problem["s"], problem["t"])
        reference_cost = sum(data["cost"] * (reference_flow[u][v] - reference_flow[v].get(u, 0.0)) for u, v, data in graph.edges(data=True))
        answer_cost = float(np.sum(cost * flows))
        return source_balance >= maximum - 1e-5 and sink_balance >= maximum - 1e-5 and answer_cost <= reference_cost + 1e-5
    except Exception:
        return False
