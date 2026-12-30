import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        graph = scipy.sparse.csr_matrix(
            (problem["data"], problem["indices"], problem["indptr"]),
            shape=problem["shape"],
        )
        submitted = np.asarray(solution["distance_matrix"], dtype=object)
        size = graph.shape[0]
        if graph.shape != (size, size) or submitted.shape != (size, size):
            return False
        expected = scipy.sparse.csgraph.shortest_path(graph, method="D", directed=False)
        for row in range(size):
            for column in range(size):
                value = submitted[row, column]
                target = expected[row, column]
                if np.isinf(target):
                    if value is None:
                        continue
                    number = float(value)
                    if not np.isposinf(number):
                        return False
                else:
                    number = float(value)
                    if not np.isfinite(number) or not np.isclose(number, target, rtol=1e-9, atol=1e-8):
                        return False
        return True
    except Exception:
        return False
