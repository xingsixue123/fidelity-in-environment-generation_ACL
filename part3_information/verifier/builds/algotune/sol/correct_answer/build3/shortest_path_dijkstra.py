import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

def is_solution(problem, solution) -> bool:
    try:
        n=problem['shape'][0]; raw=solution['distance_matrix']
        if len(raw)!=n or any(len(row)!=n for row in raw): return False
        d=np.array([[np.inf if v is None else float(v) for v in row] for row in raw])
        if d.shape!=(n,n) or np.any(np.isnan(d)) or np.any(np.isneginf(d)): return False
        g=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
        ref=shortest_path(g,directed=False)
        return bool(np.array_equal(np.isinf(d),np.isinf(ref)) and np.allclose(d[~np.isinf(ref)],ref[~np.isinf(ref)],rtol=1e-7,atol=1e-8))
    except Exception: return False
