import networkx as nx
import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, list):
            return False
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        s, t = problem["s"], problem["t"]
        n = capacity.shape[0]
        if capacity.shape != cost.shape or capacity.ndim != 2 or not np.all(np.isfinite(capacity)) or not np.all(np.isfinite(cost)):
            return False
        if isinstance(solution, np.ndarray):
            if type(solution) is not np.ndarray or solution.ndim != 2:
                return False
        elif not isinstance(solution, list) or len(solution) != n:
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        if np.any(flow < -1e-5) or np.any(flow > capacity + 1e-5) or np.any(np.diag(flow) > 1e-5):
            return False
        if np.any(np.minimum(flow, flow.T) > 1e-5) or np.any(flow[(capacity == 0)]) > 1e-5:
            return False
        residual = flow.sum(axis=1) - flow.sum(axis=0)
        residual[s] = residual[t] = 0.0
        if not np.all(np.abs(residual) <= 1e-5):
            return False
        total = float(flow[s].sum() - flow[:, s].sum())
        if abs(float(flow[:, t].sum() - flow[t].sum()) - total) > 1e-5:
            return False
        G = nx.DiGraph()
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    G.add_edge(i, j, capacity=capacity[i, j], weight=cost[i, j])
        reference_flow = nx.max_flow_min_cost(G, s, t)
        reference_total = nx.maximum_flow_value(G, s, t)
        reference_cost = nx.cost_of_flow(G, reference_flow, weight="weight")
        return total >= reference_total - 1e-5 and float(np.sum(flow * cost)) <= float(reference_cost) + 1e-5
    except Exception:
        return False
