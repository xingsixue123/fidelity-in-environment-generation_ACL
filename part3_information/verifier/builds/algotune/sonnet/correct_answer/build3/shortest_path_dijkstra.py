"""Validator for shortest_path_dijkstra: the full distance matrix must equal scipy's all-pairs Dijkstra result
(same call as the task: method 'D', undirected).  Unreachable pairs may be None or +inf; NaN / -inf / wrong shape are
rejected.  Finite entries are compared with rtol 1e-9."""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['shape'][0])
        if int(problem['shape'][1]) != n:
            return False
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        dm = solution['distance_matrix']
        if isinstance(dm, np.ndarray):
            if dm.shape != (n, n) or dm.dtype.kind not in 'iuf':
                return False
            D = dm.astype(np.float64)
        else:
            if not isinstance(dm, (list, tuple)) or len(dm) != n:
                return False
            obj = np.empty((n, n), dtype=object)
            for i, row in enumerate(dm):
                if isinstance(row, np.ndarray):
                    row = row.tolist()
                if not isinstance(row, (list, tuple)) or len(row) != n:
                    return False
                obj[i, :] = row
            none_mask = np.equal(obj, None)
            if none_mask.any():
                obj[none_mask] = np.inf
            D = np.empty((n, n), dtype=np.float64)
            try:
                D[:] = obj.astype(np.float64)
            except (TypeError, ValueError):
                return False
        if np.any(np.isnan(D)) or np.any(D == -np.inf):
            return False
        G = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=(n, n))
        R = scipy.sparse.csgraph.shortest_path(csgraph=G, method='D', directed=False)
        inf_R = np.isinf(R)
        inf_D = np.isinf(D)
        if not np.array_equal(inf_R, inf_D):
            return False
        fin = ~inf_R
        if not np.allclose(D[fin], R[fin], rtol=1e-9, atol=1e-9):
            return False
        return True
    except Exception:
        return False
