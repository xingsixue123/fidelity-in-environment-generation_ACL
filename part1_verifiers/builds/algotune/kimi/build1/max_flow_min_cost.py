import numpy as np
from collections import deque


def _min_cost_max_flow(capacity, cost, source, sink):
    size = len(capacity)
    remaining = capacity.copy()
    arc_cost = np.zeros_like(cost)
    for row in range(size):
        for column in range(size):
            if capacity[row, column] > 0:
                arc_cost[row, column] = cost[row, column]
                arc_cost[column, row] = -cost[row, column]
    total_flow = 0
    total_cost = 0
    while True:
        distances = [None] * size
        predecessor = [-1] * size
        distances[source] = 0
        queue = deque([source])
        queued = {source}
        while queue:
            row = queue.popleft()
            queued.remove(row)
            for column in range(size):
                if remaining[row, column] <= 0:
                    continue
                candidate = distances[row] + int(arc_cost[row, column])
                if distances[column] is None or candidate < distances[column]:
                    distances[column] = candidate
                    predecessor[column] = row
                    if column not in queued:
                        queue.append(column)
                        queued.add(column)
        if distances[sink] is None:
            return total_flow, total_cost
        amount = None
        node = sink
        while node != source:
            previous = predecessor[node]
            capacity_here = int(remaining[previous, node])
            amount = capacity_here if amount is None else min(amount, capacity_here)
            node = previous
        node = sink
        while node != source:
            previous = predecessor[node]
            remaining[previous, node] -= amount
            remaining[node, previous] += amount
            node = previous
        total_flow += amount
        total_cost += amount * int(distances[sink])


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=int)
        cost = np.asarray(problem["cost"], dtype=int)
        flow = np.asarray(solution, dtype=object)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape:
            return False
        size = capacity.shape[0]
        source, sink = int(problem["s"]), int(problem["t"])
        if flow.shape != (size, size) or not (0 <= source < size and 0 <= sink < size):
            return False
        numeric_flow = np.zeros((size, size), dtype=int)
        for row in range(size):
            for column in range(size):
                value = float(flow[row, column])
                if not np.isfinite(value) or not np.isclose(value, round(value), rtol=0, atol=1e-8):
                    return False
                numeric_flow[row, column] = int(round(value))
        if np.any(numeric_flow < 0) or np.any(numeric_flow > capacity):
            return False
        balance = numeric_flow.sum(axis=1) - numeric_flow.sum(axis=0)
        internal = [node for node in range(size) if node not in (source, sink)]
        if np.any(balance[internal] != 0) or balance[source] != -balance[sink] or balance[source] < 0:
            return False
        expected_value, optimal_cost = _min_cost_max_flow(capacity, cost, source, sink)
        if int(balance[source]) != int(expected_value):
            return False
        submitted_cost = int(np.sum(numeric_flow * cost))
        return submitted_cost == int(optimal_cost)
    except Exception:
        return False
