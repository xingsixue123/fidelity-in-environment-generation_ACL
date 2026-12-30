import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=float)
        Q = np.asarray(problem['query_points'], dtype=float)
        z = np.asarray(solution['log_density'], dtype=float)
        if z.shape != (len(Q),) or np.isposinf(z).any():
            return False
        ref = KernelDensity(kernel=problem['kernel'], bandwidth=problem['bandwidth']).fit(X).score_samples(Q)
        return bool(np.allclose(z, ref, rtol=2e-5, atol=1e-5, equal_nan=True))
    except Exception:
        return False
