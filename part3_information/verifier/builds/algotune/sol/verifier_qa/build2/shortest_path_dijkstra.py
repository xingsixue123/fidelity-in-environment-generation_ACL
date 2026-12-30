import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def is_solution(problem, solution) -> bool:
    try:
        try:
            graph=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
            ref=shortest_path(graph,method='D',directed=False)
        except Exception:
            return isinstance(solution,dict) and solution.get('distance_matrix') == []
        ans=solution['distance_matrix']
        if not isinstance(ans,(list,tuple,np.ndarray)) or len(ans)!=len(ref): return False
        if any(len(row)!=len(ref) for row in ans): return False
        out=np.array([[np.inf if x is None else float(x) for x in row] for row in ans])
        return bool(np.array_equal(np.isposinf(out),np.isposinf(ref)) and np.allclose(out[np.isfinite(ref)],ref[np.isfinite(ref)],rtol=1e-5,atol=1e-8))
    except Exception:
        return False
