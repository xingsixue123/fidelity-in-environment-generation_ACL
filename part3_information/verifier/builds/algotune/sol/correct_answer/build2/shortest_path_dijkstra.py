import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        graph = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        expected = shortest_path(graph, method='D', directed=False)
        raw = np.asarray(solution['distance_matrix'], dtype=object)
        if raw.shape != expected.shape:
            return False
        given = np.array([[np.inf if v is None else float(v) for v in row] for row in raw])
        return bool(np.array_equal(np.isposinf(given), np.isposinf(expected))
                    and not np.isneginf(given).any()
                    and np.allclose(given[np.isfinite(expected)], expected[np.isfinite(expected)], rtol=1e-6, atol=1e-7))
    except BaseException:
        return False
