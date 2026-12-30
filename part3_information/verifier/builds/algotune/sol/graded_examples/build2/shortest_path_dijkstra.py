import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        raw = solution['distance_matrix']
        if isinstance(raw, list) and any(isinstance(row, np.ndarray) for row in raw):
            return False
        n = problem['shape'][0]
        if len(raw) != n or any(len(row) != n for row in raw):
            return False
        z = np.array([[np.inf if v is None else float(v) for v in row] for row in raw])
        if np.isnan(z).any() or np.isneginf(z).any():
            return False
        G = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        ref = shortest_path(G, method='D', directed=False)
        return bool(np.allclose(z, ref, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
