import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def _unreachable(value):
    if value is None:
        return True
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("none", "inf", "infinity", "+inf", "-inf"):
            return True
        try:
            value = float(text)
        except Exception:
            return False
    try:
        number = float(value)
    except Exception:
        return False
    return bool(np.isinf(number))


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=tuple(problem["shape"]),
        )
        n = int(problem["shape"][0])
        expected = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)

        matrix = solution["distance_matrix"]
        rows = list(matrix)
        if len(rows) != n:
            return False
        finite_values = expected[np.isfinite(expected)]
        scale = max(1.0, float(np.max(finite_values)) if finite_values.size else 1.0)
        atol = 1e-8 * scale

        for i in range(n):
            row = list(rows[i])
            if len(row) != n:
                return False
            for j in range(n):
                value = row[j]
                if np.isinf(expected[i, j]):
                    if not _unreachable(value):
                        return False
                else:
                    if _unreachable(value):
                        return False
                    number = float(value)
                    if not np.isfinite(number) or number < -atol:
                        return False
                    if abs(number - expected[i, j]) > atol + 1e-7 * abs(expected[i, j]):
                        return False
        return True
    except Exception:
        return False
