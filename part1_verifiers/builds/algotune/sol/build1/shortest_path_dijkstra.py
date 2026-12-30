import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution, allow_none=True): return False
        n=problem['shape'][0]; raw=solution['distance_matrix']
        if len(raw)!=n or any(len(row)!=n for row in raw): return False
        D=np.array([[np.inf if x is None else float(x) for x in row] for row in raw])
        if np.isnan(D).any() or np.isneginf(D).any():return False
        graph=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
        expected=shortest_path(graph,directed=False)
        return bool(np.array_equal(np.isinf(D),np.isinf(expected)) and np.allclose(D[np.isfinite(expected)],expected[np.isfinite(expected)],rtol=1e-7,atol=1e-7))
    except BaseException:return False
