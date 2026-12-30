
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
def _check(problem,solution):
    if not isinstance(solution,dict): return False
    raw=solution['distance_matrix']; n=problem['shape'][0]
    if not isinstance(raw,list) or len(raw)!=n or any(not isinstance(row,list) or len(row)!=n for row in raw): return False
    out=np.array([[np.inf if z is None else z for z in row] for row in raw],dtype=float)
    if out.shape!=(n,n) or np.isnan(out).any() or np.isneginf(out).any(): return False
    graph=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
    ref=shortest_path(graph,method='D',directed=False)
    return bool(np.array_equal(np.isinf(out),np.isinf(ref)) and np.allclose(out[~np.isinf(ref)],ref[~np.isinf(ref)],rtol=1e-7,atol=1e-7))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
