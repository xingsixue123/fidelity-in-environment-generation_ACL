import numpy as np
from sklearn.neighbors import KernelDensity

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict): return False
        v=np.asarray(solution['log_density'],dtype=float)
        q=np.asarray(problem['query_points'],dtype=float)
        if v.shape != (len(q),): return False
        ref=KernelDensity(kernel=problem['kernel'],bandwidth=float(problem['bandwidth'])).fit(np.asarray(problem['data_points'],dtype=float)).score_samples(q)
        return bool(np.allclose(v,ref,rtol=1e-6,atol=1e-6,equal_nan=False))
    except Exception: return False
