import networkx as nx
import numpy as np


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = _as_real(solution)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape or flow.shape != capacity.shape:
            return False
        if not all(np.all(np.isfinite(array)) for array in (capacity, cost, flow)):
            return False
        n = len(capacity)
        source, sink = int(problem["s"]), int(problem["t"])
        scale = max(1.0, float(np.max(capacity, initial=0.0)))
        if np.any(flow < -1e-8 * scale) or np.any(flow > capacity + 1e-8 * scale):
            return False
        net_out = np.sum(flow, axis=1) - np.sum(flow, axis=0)
        internal = np.ones(n, dtype=bool)
        internal[[source, sink]] = False
        if np.any(np.abs(net_out[internal]) > 1e-7 * scale):
            return False
        value = float(net_out[source])
        if value < -1e-8 * scale or abs(value + float(net_out[sink])) > 1e-7 * scale:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for first in range(n):
            for second in range(n):
                if capacity[first, second] > 0.0:
                    graph.add_edge(first, second, capacity=float(capacity[first, second]), cost=float(cost[first, second]))
        reference_flow = nx.max_flow_min_cost(graph, source, sink, weight="cost")
        reference_value = sum(reference_flow.get(source, {}).values()) - sum(reference_flow.get(node, {}).get(source, 0.0) for node in range(n))
        reference_cost = sum(reference_flow.get(first, {}).get(second, 0.0) * cost[first, second] for first in range(n) for second in range(n))
        candidate_cost = float(np.sum(flow * cost))
        tolerance = 1e-7 * max(1.0, abs(float(reference_value)), abs(float(reference_cost)))
        return bool(abs(value - reference_value) <= tolerance and abs(candidate_cost - reference_cost) <= tolerance)
    except Exception:
        return False
