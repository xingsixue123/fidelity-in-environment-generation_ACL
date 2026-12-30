import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution["log_density"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        data = np.asarray(problem["data_points"], dtype=float)
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        expected = model.score_samples(queries)
        if np.all(np.isneginf(expected) | np.isnan(expected)):
            return bool(values.shape == expected.shape and np.all(np.isneginf(values) | np.isnan(values)))
        if values.shape != (len(queries),):
            return False
        if np.any(np.isnan(values)) or np.any(np.isposinf(values)):
            return False
        if not np.array_equal(np.isneginf(values), np.isneginf(expected)):
            return False
        return bool(np.allclose(values, expected, rtol=1e-5, atol=1e-6))
    except Exception:
        return False
