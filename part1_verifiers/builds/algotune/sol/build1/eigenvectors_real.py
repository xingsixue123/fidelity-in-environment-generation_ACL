import numpy as np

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
        if not _numeric_output(solution): return False
        A = np.asarray(problem, dtype=float)
        if not isinstance(solution, (tuple, list)) or len(solution) != 2: return False
        w = np.asarray(solution[0], dtype=float)
        V = np.asarray(solution[1], dtype=float)
        n = A.shape[0]
        if A.shape != (n,n) or w.shape != (n,) or V.shape != (n,n) or not (np.isfinite(w).all() and np.isfinite(V).all()): return False
        scale = max(1., np.linalg.norm(A, ord=2))
        return bool(np.all(np.diff(w) <= 1e-7*scale) and np.allclose(V@V.T,np.eye(n),rtol=0,atol=2e-6) and np.linalg.norm(A@V.T - V.T*w,ord='fro') <= 2e-6*scale*np.sqrt(n))
    except BaseException: return False
