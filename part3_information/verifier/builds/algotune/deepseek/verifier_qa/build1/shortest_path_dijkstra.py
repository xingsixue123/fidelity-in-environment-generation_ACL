import math
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        shape = tuple(int(v) for v in problem["shape"])
        reference = None
        try:
            graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
            reference = np.asarray(scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False), dtype=float)
        except Exception:
            reference = None

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        raw = solution["distance_matrix"]
        if reference is None:
            if isinstance(raw, np.ndarray):
                return bool(raw.size == 0)
            return raw == [] or raw == ()
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        n = reference.shape[0]
        if len(raw) != n:
            return False

        for i in range(n):
            row = raw[i]
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != n:
                return False
            for j in range(n):
                value = row[j]
                want = float(reference[i, j])
                if math.isinf(want):
                    if value is None:
                        continue
                    try:
                        got = float(value)
                    except Exception:
                        return False
                    if not math.isinf(got):
                        return False
                else:
                    if value is None:
                        return False
                    try:
                        got = float(value)
                    except Exception:
                        return False
                    if not math.isfinite(got):
                        return False
                    if abs(got - want) > 1e-8 + 1e-5 * abs(want):
                        return False
        return True
    except Exception:
        return False
