import networkx as nx
import numpy as np

from _validator_utils import finite_array, numeric_array


def is_solution(problem, solution) -> bool:
    try:
        capacities = finite_array(problem["capacity"])
        costs = finite_array(problem["cost"])
        source = int(problem["s"])
        sink = int(problem["t"])
        if capacities is None or costs is None or capacities.ndim != 2 or costs.shape != capacities.shape:
            return False
        n_nodes = capacities.shape[0]
        if not (0 <= source < n_nodes and 0 <= sink < n_nodes):
            return False
        flow = numeric_array(solution)
        if flow is None or flow.shape != capacities.shape or not np.all(np.isfinite(flow)):
            return False
        if np.any(flow < -1e-7) or np.any(flow > capacities + 1.0 * np.maximum(1.0, np.abs(capacities))):
            return False
        balance = flow.sum(axis=0) - flow.sum(axis=1)
        expected_balance = np.zeros(n_nodes)
        expected_balance[source] = -1
        expected_balance[sink] = 1
        net_flow = float(flow[source, :].sum() - flow[:, source].sum())
        if net_flow <= 1e-8:
            return False
        residual_balance = balance.copy()
        residual_balance[source] += net_flow
        residual_balance[sink] -= net_flow
        if not np.allclose(residual_balance, 0.0, atol=1e-6, rtol=1e-6):
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n_nodes))
        graph.add_edges_from((i, j, {"capacity": capacities[i, j], "weight": costs[i, j]}) for i in range(n_nodes) for j in range(n_nodes) if capacities[i, j] > 0)
        max_flow = nx.maximum_flow_value(graph, source, sink)
        if abs(net_flow - max_flow) > 1e-6:
            return False
        min_cost_flow = nx.max_flow_min_cost(graph, source, sink)
        min_cost = nx.cost_of_flow(graph, min_cost_flow)
        computed_cost = float(np.sum(flow * costs))
        return computed_cost <= min_cost + 1e-6 * max(1.0, abs(min_cost))
    except Exception:
        return False

