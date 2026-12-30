
import numpy as np
from sklearn.neighbors import KernelDensity
def _check(problem,solution):
    if not isinstance(solution,dict): return False
    v=np.asarray(solution['log_density'],dtype=float)
    q=np.asarray(problem['query_points']); x=np.asarray(problem['data_points'])
    if v.shape!=(len(q),) or np.isnan(v).any() or np.isposinf(v).any(): return False
    ref=KernelDensity(kernel=problem['kernel'],bandwidth=problem['bandwidth']).fit(x).score_samples(q)
    return bool(np.allclose(v,ref,rtol=1e-6,atol=1e-7))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
