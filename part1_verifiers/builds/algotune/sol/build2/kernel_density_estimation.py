import numpy as np
from sklearn.neighbors import KernelDensity

def is_solution(problem, solution) -> bool:
    try:
        X=np.asarray(problem['data_points'],dtype=float)
        Q=np.asarray(problem['query_points'],dtype=float)
        y=np.asarray(solution['log_density'],dtype=float)
        if y.shape!=(len(Q),) or np.any(np.isnan(y)) or np.any(np.isposinf(y)):
            return False
        expected=KernelDensity(kernel=problem['kernel'],bandwidth=float(problem['bandwidth'])).fit(X).score_samples(Q)
        return bool(np.allclose(y,expected,rtol=1e-6,atol=1e-6))
    except Exception:
        return False
