import math
from numbers import Real
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=problem["shape"])
        reference = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
        candidate = np.asarray(solution["distance_matrix"], dtype=object)
        if candidate.shape != reference.shape:
            return False
        for i in range(reference.shape[0]):
            for j in range(reference.shape[1]):
                value = candidate[i, j]
                if np.isinf(reference[i, j]):
                    if value is None:
                        continue
                    if not isinstance(value, Real) or isinstance(value, (bool, np.bool_)) or not math.isinf(float(value)) or float(value) < 0:
                        return False
                else:
                    if not isinstance(value, Real) or isinstance(value, (bool, np.bool_)) or not math.isfinite(float(value)):
                        return False
                    if not math.isclose(float(value), float(reference[i, j]), rel_tol=2e-7, abs_tol=1e-8):
                        return False
        return True
    except Exception:
        return False
