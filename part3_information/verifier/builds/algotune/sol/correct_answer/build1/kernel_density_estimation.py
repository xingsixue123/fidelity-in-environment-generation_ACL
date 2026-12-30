import numpy as np
from sklearn.neighbors import KernelDensity

def is_solution(problem, solution) -> bool:
    try:
        values=np.asarray(solution['log_density'],dtype=float)
        queries=np.asarray(problem['query_points'],dtype=float)
        if values.shape!=(len(queries),) or np.any(np.isnan(values)) or np.any(np.isposinf(values)):
            return False
        kde=KernelDensity(kernel=problem['kernel'],bandwidth=float(problem['bandwidth']))
        kde.fit(np.asarray(problem['data_points'],dtype=float))
        expected=kde.score_samples(queries)
        return np.array_equal(np.isneginf(values),np.isneginf(expected)) and np.allclose(values[np.isfinite(expected)],expected[np.isfinite(expected)],rtol=1e-6,atol=1e-6)
    except Exception:
        return False
