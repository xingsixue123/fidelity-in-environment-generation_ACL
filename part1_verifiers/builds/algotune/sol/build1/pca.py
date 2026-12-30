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
        X=np.asarray(problem['X'],dtype=float); k=int(problem['n_components']); V=np.asarray(solution,dtype=float); d=X.shape[1]
        if V.shape!=(k,d) or not np.isfinite(V).all() or not np.allclose(V@V.T,np.eye(k),atol=2e-5,rtol=0): return False
        X=X-X.mean(axis=0)
        captured=np.linalg.norm(X@V.T,'fro')**2
        top=np.linalg.svd(X,compute_uv=False)[:k]; optimum=np.dot(top,top)
        return bool(captured >= optimum-2e-5*max(1,optimum))
    except BaseException: return False
