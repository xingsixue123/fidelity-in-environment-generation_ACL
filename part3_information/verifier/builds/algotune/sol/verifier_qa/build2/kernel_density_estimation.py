import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=float)
        Q = np.asarray(problem['query_points'], dtype=float)
        ans = np.asarray(solution['log_density'], dtype=float)
        if ans.shape != (len(Q),) or np.isnan(ans).any():
            return False
        ref = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth'])).fit(X).score_samples(Q)
        if not np.array_equal(np.isfinite(ans), np.isfinite(ref)):
            return False
        return np.allclose(ans[np.isfinite(ref)], ref[np.isfinite(ref)], rtol=1e-4, atol=1e-6)
    except Exception:
        return False
