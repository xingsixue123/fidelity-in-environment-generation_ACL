import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

def is_solution(problem, solution) -> bool:
    try:
        graph=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
        expected=shortest_path(graph,method='D',directed=False)
        raw=solution['distance_matrix']
        n=expected.shape[0]
        if len(raw)!=n or any(len(row)!=n for row in raw):
            return False
        actual=np.array([[np.inf if v is None else float(v) for v in row] for row in raw])
        finite=np.isfinite(expected)
        return bool(np.all(np.isfinite(actual[finite])) and np.all(np.isposinf(actual[~finite])) and np.allclose(actual[finite],expected[finite],rtol=1e-7,atol=1e-7))
    except Exception:
        return False
