import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['shape'][0])
        graph = scipy.sparse.csr_matrix(
            (problem['data'], problem['indices'], problem['indptr']),
            shape=tuple(problem['shape']),
        )
        ref = scipy.sparse.csgraph.shortest_path(
            csgraph=graph, method='D', directed=False
        )
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        M = solution['distance_matrix']
        # The benchmark's reference output is a list of lists; reject array-like replacements.
        if not isinstance(M, (list, tuple)) or len(M) != n:
            return False
        rows = []
        for row in M:
            if not isinstance(row, (list, tuple)) or len(row) != n:
                return False
            rows.append(row)

        for i in range(n):
            for j in range(n):
                v = rows[i][j]
                r = ref[i, j]
                if not np.isfinite(r):
                    if v is None:
                        continue
                    try:
                        if np.isinf(v) and float(v) > 0:
                            continue
                    except Exception:
                        return False
                    return False
                if v is None:
                    return False
                try:
                    fv = float(v)
                except Exception:
                    return False
                if not np.isfinite(fv) or fv < -1e-9:
                    return False
                if not np.isclose(fv, r, rtol=1e-6, atol=1e-8):
                    return False
        return True
    except Exception:
        return False
