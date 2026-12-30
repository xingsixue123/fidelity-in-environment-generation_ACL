import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem['data_points'], dtype=float)
        q = np.asarray(problem['query_points'], dtype=float)
        given = np.asarray(solution['log_density'], dtype=float)
        if given.shape != (len(q),) or np.isnan(given).any():
            return False
        kde = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth']))
        expected = kde.fit(x).score_samples(q)
        return bool(np.allclose(given, expected, rtol=1e-6, atol=1e-6))
    except BaseException:
        return False
