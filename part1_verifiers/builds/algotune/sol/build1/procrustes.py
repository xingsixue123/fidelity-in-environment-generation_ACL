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
        A=np.asarray(problem['A'],dtype=float); B=np.asarray(problem['B'],dtype=float); G=np.asarray(solution['solution'],dtype=float); n=A.shape[0]
        if G.shape!=(n,n) or not np.isfinite(G).all() or not np.allclose(G.T@G,np.eye(n),rtol=0,atol=2e-6): return False
        singular=np.linalg.svd(B@A.T,compute_uv=False)
        trace=np.sum(G*(B@A.T))
        return bool(trace >= singular.sum()-2e-6*max(1,singular.sum()))
    except BaseException: return False
