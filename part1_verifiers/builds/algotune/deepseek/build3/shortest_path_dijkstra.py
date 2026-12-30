"""Validator for the all-pairs shortest path task."""
import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=tuple(problem["shape"]),
        )
        reference = scipy.sparse.csgraph.shortest_path(
            csgraph=graph, method="D", directed=False
        )

        dm = solution["distance_matrix"]
        n = reference.shape[0]
        if len(dm) != n:
            return False

        atol = 1e-6
        rtol = 1e-9
        for i in range(n):
            row = dm[i]
            if len(row) != n:
                return False
            for j in range(n):
                ref = reference[i, j]
                got = row[j]
                if np.isinf(ref):
                    # Unreachable: accept None or an infinite value.
                    if got is None:
                        continue
                    if isinstance(got, (str, bytes)):
                        return False
                    try:
                        g = float(got)
                    except Exception:
                        return False
                    if not np.isinf(g):
                        return False
                else:
                    if got is None or isinstance(got, (str, bytes)):
                        return False
                    g = float(got)
                    if not np.isfinite(g):
                        return False
                    if abs(g - ref) > atol + rtol * max(1.0, abs(ref)):
                        return False
        return True
    except Exception:
        return False
