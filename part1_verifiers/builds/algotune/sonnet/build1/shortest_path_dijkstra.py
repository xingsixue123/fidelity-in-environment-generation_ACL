"""Validator for shortest_path_dijkstra: all-pairs shortest path distances of the undirected CSR graph.
None / inf / NaN-free; unreachable pairs must be None (or inf)."""
import math
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution):
    try:
        graph = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']),
                                        shape=tuple(problem['shape']))
        n = graph.shape[0]
        ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method='D', directed=False)
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        dm = solution['distance_matrix']
        if isinstance(dm, np.ndarray) and dm.dtype.kind in 'fiu':
            if dm.shape != (n, n):
                return False
            D = dm.astype(np.float64)
            if np.any(np.isnan(D)):
                return False
        else:
            if isinstance(dm, np.ndarray):   # object arrays (None for unreachable pairs)
                dm = dm.tolist()
            if not hasattr(dm, '__len__') or len(dm) != n:
                return False
            D = np.empty((n, n), dtype=np.float64)
            for i in range(n):
                row = dm[i]
                if isinstance(row, np.ndarray):
                    if row.shape != (n,) or row.dtype.kind not in 'fiuO':
                        return False
                    row = row.tolist()
                if len(row) != n:
                    return False
                for j in range(n):
                    v = row[j]
                    if v is None:
                        D[i, j] = np.inf
                    elif isinstance(v, (bool, np.bool_)):
                        return False
                    elif isinstance(v, (int, float, np.integer, np.floating)):
                        v = float(v)
                        if math.isnan(v):
                            return False
                        D[i, j] = v
                    else:
                        return False
        inf_ref = np.isinf(ref)
        inf_sol = np.isinf(D)
        if np.any(D == -np.inf):
            return False
        if not np.array_equal(inf_ref, inf_sol):
            return False
        fin = ~inf_ref
        a = D[fin]
        b = ref[fin]
        return bool(np.all(np.abs(a - b) <= 1e-9 * np.maximum(1.0, np.abs(b))))
    except Exception:
        return False
