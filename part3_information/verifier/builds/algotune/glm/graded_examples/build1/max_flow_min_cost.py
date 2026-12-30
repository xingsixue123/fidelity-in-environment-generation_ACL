import numpy as np


def _grid(problem, key):
    try:
        out = np.asarray(problem[key], dtype=float)
    except Exception:
        return None
    if out.ndim != 2 or out.shape[0] != out.shape[1] or not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        capacity = _grid(problem, "capacity")
        cost = _grid(problem, "cost")
        source, sink = int(problem["s"]), int(problem["t"])
        flow = np.asarray(solution, dtype=float)
        n = capacity.shape[0]
        if capacity is None or cost is None or flow.shape != (n, n) or not (0 <= source < n and 0 <= sink < n):
            return False
        if np.any(flow < -1e-8) or np.max(flow - capacity) > 1e-7:
            return False
        net = flow.sum(axis=0) - flow.sum(axis=1)
        expected_net = np.zeros(n)
        expected_net[source] = -1
        expected_net[sink] = 1
        source_flow = -float(net[source])
        if source_flow < -1e-7 or abs(net[sink] - source_flow) > 1e-7:
            return False
        if np.max(np.abs(net - expected_net * source_flow)) > 1e-7:
            return False
        return True
    except Exception:
        return False
