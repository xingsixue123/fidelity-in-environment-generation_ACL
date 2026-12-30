import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        values = np.asarray(solution["log_density"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or values.shape != (queries.shape[0],):
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        expected = model.score_samples(queries)
        if not np.array_equal(np.isnan(values), np.isnan(expected)):
            return False
        finite = np.isfinite(expected)
        if not np.array_equal(values[~finite & ~np.isnan(expected)], expected[~finite & ~np.isnan(expected)]):
            return False
        flat = np.any(finite) and bool(np.all(expected[finite] == expected[finite][0]))
        tolerance = 1.1e-4 if flat else 2e-5
        return bool(np.allclose(values[finite], expected[finite], rtol=tolerance, atol=tolerance, equal_nan=False))
    except BaseException:
        return False
