import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
import functools

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

@safe
def is_solution(problem, solution):
    A = csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
    expected = shortest_path(A, method='D', directed=False)
    rows=solution['distance_matrix']
    if not isinstance(rows,list) or any(not isinstance(row,list) for row in rows):
        return False
    raw = np.asarray(rows,dtype=object)
    if raw.shape != expected.shape:
        return False
    out = np.empty(expected.shape, dtype=float)
    for idx, value in np.ndenumerate(raw):
        out[idx] = np.inf if value is None else float(value)
    if np.any(np.isnan(out)) or np.any(np.isneginf(out)):
        return False
    return np.array_equal(np.isinf(out),np.isinf(expected)) and np.allclose(out[np.isfinite(expected)],expected[np.isfinite(expected)],rtol=1e-7,atol=1e-7)
