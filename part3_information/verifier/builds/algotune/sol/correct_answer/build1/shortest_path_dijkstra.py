import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['shape'][0])
        raw = np.asarray(solution['distance_matrix'],dtype=object)
        if raw.shape != (n,n):
            return False
        D=np.empty((n,n),dtype=float)
        for i in range(n):
            for j in range(n):
                D[i,j]=np.inf if raw[i,j] is None else float(raw[i,j])
        if np.any(np.isnan(D)) or np.any(np.isneginf(D)):
            return False
        graph=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=(n,n))
        expected=shortest_path(graph,directed=False)
        return np.array_equal(np.isinf(D),np.isinf(expected)) and np.allclose(D[np.isfinite(expected)],expected[np.isfinite(expected)],rtol=1e-7,atol=1e-7)
    except Exception:
        return False
