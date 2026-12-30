import numpy as np


def _is_real(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def is_solution(problem, solution) -> bool:
    try:
        import scipy.sparse
        import scipy.sparse.csgraph

        if not isinstance(solution, dict) or "distance_matrix" not in solution:
            return False
        dm = solution["distance_matrix"]
        n = int(problem["shape"][0])
        if int(problem["shape"][1]) != n:
            return False
        # plain Python containers (list of lists), as in the reference output; numpy arrays are not accepted
        if not isinstance(dm, (list, tuple)) or len(dm) != n:
            return False
        D = np.empty((n, n), dtype=np.float64)
        for i, row in enumerate(dm):
            if not isinstance(row, (list, tuple)) or len(row) != n:
                return False
            for j, x in enumerate(row):
                if x is None:
                    D[i, j] = np.inf
                elif _is_real(x):
                    D[i, j] = float(x)
                else:
                    return False
        if np.any(np.isnan(D)) or np.any(D == -np.inf):
            return False

        graph = scipy.sparse.csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=(n, n))
        ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)

        inf_ref = np.isinf(ref)
        inf_sol = np.isinf(D)
        if not np.array_equal(inf_ref, inf_sol):
            return False
        fin = ~inf_ref
        if np.any(np.abs(D[fin] - ref[fin]) > 1e-9 * np.maximum(1.0, np.abs(ref[fin]))):
            return False
        return True
    except Exception:
        return False
