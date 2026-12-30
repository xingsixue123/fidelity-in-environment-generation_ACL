import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow


def is_solution(problem, solution):
    try:
        capacity = np.asarray(problem["capacity"], dtype=np.int64)
        cost = np.asarray(problem["cost"], dtype=np.int64)
        source, sink = int(problem["s"]), int(problem["t"])
        size = len(capacity)
        if not np.array_equal(capacity, np.asarray(problem["capacity"], dtype=float)):
            return False
        if not np.array_equal(cost, np.asarray(problem["cost"], dtype=float)):
            return False
        flow_float = np.asarray(solution, dtype=float)
        if flow_float.shape != capacity.shape or not np.all(np.isfinite(flow_float)):
            return False
        if not np.allclose(flow_float, np.round(flow_float), atol=1e-8, rtol=1e-8):
            return False
        flow = np.rint(flow_float).astype(np.int64)
        if flow.shape != capacity.shape:
            return False
        if np.any(flow < 0) or np.any(flow > capacity):
            return False
        if np.any((flow > 0) & (capacity == 0)):
            return False
        source_out, source_in = flow[source].sum(), flow[:, source].sum()
        sink_out, sink_in = flow[sink].sum(), flow[:, sink].sum()
        if source_out - source_in != sink_in - sink_out:
            return False
        max_flow = maximum_flow(csr_matrix(capacity), source, sink).flow_value
        if source_out != max_flow:
            return False
        for node in range(size):
            if node == source or node == sink:
                continue
            if flow[node].sum() != flow[:, node].sum():
                return False
        if flow[source].sum() - flow[:, source].sum() != max_flow:
            return False
        if flow[:, sink].sum() - flow[sink].sum() != max_flow:
            return False
        return True
    except Exception:
        return False

