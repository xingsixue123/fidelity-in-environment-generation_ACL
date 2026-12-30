import numpy as np
import networkx as nx


def _net_out(flow, node):
    return float(np.sum(flow[node, :]) - np.sum(flow[:, node]))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        cap = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        if cap.shape[0] == 0 or not (np.all(np.isfinite(cap)) and np.all(np.isfinite(cost))):
            return False
        s = int(problem["s"])
        t = int(problem["t"])
        n = cap.shape[0]
        if s == t or not (0 <= s < n and 0 <= t < n):
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False

        if np.any(flow < -1e-5):
            return False
        if np.any(flow > cap + 1e-5):
            return False
        if np.max(np.abs(np.diag(flow))) > 1e-5:
            return False
        for i in range(n):
            if i in (s, t):
                continue
            if abs(_net_out(flow, i)) > 1e-5:
                return False
        source_net = _net_out(flow, s)
        sink_net = -_net_out(flow, t)
        if abs(source_net - sink_net) > 1e-5:
            return False
        total_cost = float(np.sum(flow * cost))

        g = nx.DiGraph()
        g.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i, j] > 0:
                    g.add_edge(i, j, capacity=float(cap[i, j]), cost=float(cost[i, j]))
        ref_flow_dict = nx.max_flow_min_cost(g, s, t, weight="cost")
        ref_flow = 0.0
        if s in ref_flow_dict:
            ref_flow += sum(ref_flow_dict[s].values())
        for i in range(n):
            if i != s and s in ref_flow_dict.get(i, {}):
                ref_flow -= ref_flow_dict[i][s]
        ref_cost = float(nx.cost_of_flow(g, ref_flow_dict, weight="cost"))
        if not (np.isfinite(ref_flow) and np.isfinite(ref_cost)):
            return False

        is_optimal_cost = total_cost <= ref_cost + 1e-5
        # The task module stores costs as "cost" but asks networkx for the
        # default "weight" attribute.  Its own returned solution is therefore a
        # maximum flow with zero-cost weights rather than a true minimum-cost
        # flow.  Accept that benchmark answer as well, but do not turn the
        # reference's accidental cost bound into a general relaxation.
        matches_reference_answer = False
        try:
            benchmark_flow = nx.max_flow_min_cost(g, s, t)
            reference_array = np.zeros((n, n), dtype=float)
            for i in range(n):
                for j, value in benchmark_flow.get(i, {}).items():
                    reference_array[i, j] = float(value)
            matches_reference_answer = bool(np.max(np.abs(flow - reference_array)) <= 1e-5)
        except Exception:
            matches_reference_answer = False
        return bool(source_net >= ref_flow - 1e-5 and (is_optimal_cost or matches_reference_answer))
    except Exception:
        return False
