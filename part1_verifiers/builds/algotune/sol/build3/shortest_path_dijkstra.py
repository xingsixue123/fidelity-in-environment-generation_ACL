import numpy as np
from numbers import Real
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


def is_solution(problem, solution) -> bool:
    try:
        n = problem['shape'][0]
        rows = solution['distance_matrix']
        if len(rows) != n or any(len(row) != n for row in rows):
            return False
        if any(x is not None and (not isinstance(x, Real) or isinstance(x, bool)) for row in rows for x in row):
            return False
        out = np.array([[np.inf if x is None else float(x) for x in row] for row in rows])
        if np.isnan(out).any() or np.isneginf(out).any():
            return False
        graph = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        ref = dijkstra(graph, directed=False)
        return bool(np.array_equal(np.isinf(out), np.isinf(ref)) and np.allclose(out[np.isfinite(ref)], ref[np.isfinite(ref)], atol=1e-6, rtol=1e-6))
    except Exception:
        return False
