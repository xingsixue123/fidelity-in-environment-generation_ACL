"""Validator for the all-pairs shortest-path task."""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if not isinstance(solution, dict) or 'distance_matrix' not in solution:
            return False
        raw = solution['distance_matrix']
        if not _is_seq(raw):
            return False
        try:
            graph = scipy.sparse.csr_matrix(
                (np.asarray(problem['data'], dtype=float),
                 np.asarray(problem['indices'], dtype=np.int64),
                 np.asarray(problem['indptr'], dtype=np.int64)),
                shape=tuple(problem['shape']))
            ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method='D',
                                                     directed=False)
            ref_ok = True
        except Exception:
            ref = None
            ref_ok = False

        if not ref_ok:
            return len(raw) == 0
        ref = np.asarray(ref, dtype=float)
        n = ref.shape[0]
        if len(raw) != n:
            return False
        for i in range(n):
            if not _is_seq(raw[i]):
                return False
            row = list(raw[i])
            if len(row) != n:
                return False
            for j, v in enumerate(row):
                rv = ref[i, j]
                if np.isfinite(rv):
                    if v is None or isinstance(v, (bool, np.bool_)):
                        return False
                    if not isinstance(v, (int, float, np.integer, np.floating)):
                        return False
                    try:
                        av = float(v)
                    except Exception:
                        return False
                    if not np.isfinite(av):
                        return False
                    if not (abs(av - rv) <= 1e-8 + 1e-5 * abs(rv)):
                        return False
                else:
                    if v is None:
                        continue
                    if isinstance(v, (bool, np.bool_)):
                        return False
                    if not isinstance(v, (int, float, np.integer, np.floating)):
                        return False
                    try:
                        av = float(v)
                    except Exception:
                        return False
                    if not (np.isinf(av) and av > 0):
                        return False
        return True
    except Exception:
        return False
