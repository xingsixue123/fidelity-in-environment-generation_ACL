import numpy as np
from sklearn.neighbors import KernelDensity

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
        X=np.asarray(problem['data_points'],dtype=float);Q=np.asarray(problem['query_points'],dtype=float)
        out=np.asarray(solution['log_density'],dtype=float)
        if out.shape!=(len(Q),) or np.isnan(out).any() or np.isposinf(out).any():return False
        expected=KernelDensity(kernel=problem['kernel'],bandwidth=float(problem['bandwidth'])).fit(X).score_samples(Q)
        return bool(np.array_equal(np.isneginf(out),np.isneginf(expected)) and np.allclose(out[np.isfinite(expected)],expected[np.isfinite(expected)],rtol=1e-5,atol=1e-5))
    except BaseException:return False
