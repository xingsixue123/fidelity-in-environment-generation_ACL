import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution):
    try:
        x = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        bandwidth = float(problem["bandwidth"])
        kernel = problem["kernel"]
        result = np.asarray(solution["log_density"], dtype=float)
        if x.ndim != 2 or queries.ndim != 2 or x.shape[1] != queries.shape[1] or bandwidth <= 0:
            return False
        model = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(x)
        expected = model.score_samples(queries)
        if result.shape != expected.shape or not np.all(np.isfinite(result)):
            return False
        return np.allclose(result, expected, atol=1e-6, rtol=1e-6)
    except Exception:
        return False

