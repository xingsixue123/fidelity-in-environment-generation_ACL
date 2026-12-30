import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        data = np.asarray(problem['data'], dtype=float)
        indices = np.asarray(problem['indices'], dtype=np.int64)
        indptr = np.asarray(problem['indptr'], dtype=np.int64)
        shape = tuple(int(x) for x in problem['shape'])
        if len(shape) != 2 or shape[0] != shape[1] or shape[0] < 0:
            return False
        n = shape[0]
        if data.ndim != 1 or indices.ndim != 1 or indptr.ndim != 1:
            return False
        if data.size != indices.size or indptr.size != n + 1:
            return False
        if not np.all(np.isfinite(data)):
            return False
        G = scipy.sparse.csr_matrix((data, indices, indptr), shape=shape)
        ref = scipy.sparse.csgraph.shortest_path(G, method='D', directed=False)
        raw = solution['distance_matrix']
        got = np.asarray(raw, dtype=object)
        if got.shape != (n, n):
            return False
        for i in range(n):
            for j in range(n):
                r = float(ref[i, j])
                v = got[i, j]
                if np.isinf(r):
                    if v is None:
                        continue
                    try:
                        if np.isinf(float(v)):
                            continue
                    except Exception:
                        pass
                    return False
                if v is None:
                    return False
                try:
                    fv = float(v)
                except Exception:
                    return False
                if not np.isfinite(fv):
                    return False
                if abs(fv - r) > 1e-6 * (1.0 + abs(r)):
                    return False
        return True
    except Exception:
        return False
