import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        values = np.asarray(solution["log_density"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1]:
            return False
        if values.shape != (len(queries),):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        expected = model.fit(data).score_samples(queries)
        finite_expected = np.isfinite(expected)
        if np.any(np.isnan(values)) or np.any(np.isposinf(values)):
            return False
        if not np.array_equal(np.isneginf(values), np.isneginf(expected)):
            return False
        if np.any(~np.isfinite(values) & finite_expected):
            return False
        return bool(np.allclose(values[finite_expected], expected[finite_expected], rtol=1e-7, atol=1e-9))
    except BaseException:
        return False
