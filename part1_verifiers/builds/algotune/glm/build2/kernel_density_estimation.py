import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if not isinstance(solution, dict):
            return False
        values = np.asarray(solution["log_density"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or bandwidth <= 0:
            return False
        if values.shape != (len(queries),) or not np.all(np.isfinite(values)):
            return False
        model = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(data)
        reference = model.score_samples(queries)
        return bool(np.all(np.abs(values - reference) <= 1e-5 * (1.0 + np.abs(reference))))
    except Exception:
        return False
