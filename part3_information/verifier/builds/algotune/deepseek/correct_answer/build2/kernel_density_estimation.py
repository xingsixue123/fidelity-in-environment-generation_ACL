import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if data.ndim != 2 or queries.ndim != 2:
            return False
        if data.shape[0] == 0 or data.shape[1] != queries.shape[1]:
            return False
        if bandwidth <= 0 or not isinstance(kernel, str):
            return False

        values = np.asarray(solution["log_density"], dtype=float).reshape(-1)
        if values.size != queries.shape[0]:
            return False

        model = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        model.fit(data)
        expected = model.score_samples(queries)

        for value, reference in zip(values, expected):
            if np.isnan(reference) or np.isnan(value):
                return False
            if reference == -np.inf:
                if not (value == -np.inf or value < -1e100):
                    return False
            elif not np.isfinite(reference):
                return False
            else:
                if not np.isfinite(value):
                    return False
                if abs(value - reference) > 1e-6 + 1e-6 * abs(reference):
                    return False
        return True
    except Exception:
        return False
