import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        dm = solution['distance_matrix']

        reference = None
        try:
            shape = tuple(problem['shape'])
            graph = scipy.sparse.csr_matrix(
                (problem['data'], problem['indices'], problem['indptr']), shape=shape
            )
            ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method='D', directed=False)
            reference = np.asarray(ref, dtype=float)
        except Exception:
            reference = None

        if reference is None:
            # If the reference cannot be computed, only an empty answer passes.
            return isinstance(dm, (list, tuple, np.ndarray)) and len(dm) == 0

        n = reference.shape[0]
        try:
            answer = np.asarray(dm, dtype=object)
        except Exception:
            return False
        if answer.shape != (n, n):
            return False
        for i in range(n):
            for j in range(n):
                r = float(reference[i, j])
                value = answer[i, j]
                if np.isinf(r):
                    if value is None:
                        continue
                    try:
                        fv = float(value)
                    except Exception:
                        return False
                    if not np.isinf(fv):
                        return False
                else:
                    if value is None:
                        return False
                    try:
                        fv = float(value)
                    except Exception:
                        return False
                    if not np.isfinite(fv):
                        return False
                    if abs(fv - r) > 1e-8 + 1e-5 * abs(r):
                        return False
        return True
    except Exception:
        return False
