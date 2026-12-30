import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=float)
        Q = np.asarray(problem['query_points'], dtype=float)
        if np.asarray(solution['log_density']).dtype.kind not in 'biuf':
            return False
        out = np.asarray(solution['log_density'], dtype=float)
        if out.shape != (len(Q),) or np.isnan(out).any() or np.isposinf(out).any():
            return False
        ref = KernelDensity(kernel=problem['kernel'], bandwidth=problem['bandwidth']).fit(X).score_samples(Q)
        return bool(np.allclose(out, ref, atol=1e-5, rtol=1e-6))
    except Exception:
        return False
