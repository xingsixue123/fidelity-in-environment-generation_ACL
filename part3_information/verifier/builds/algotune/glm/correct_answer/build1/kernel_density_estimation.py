import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        bandwidth = float(problem["bandwidth"])
        kernel = problem["kernel"]
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or len(data) == 0:
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)) or bandwidth <= 0:
            return False
        if kernel not in {"gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"}:
            return False
        values = solution["log_density"]
        if not isinstance(values, (list, tuple, np.ndarray)) or len(values) != len(queries):
            return False
        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(data)
        expected = kde.score_samples(queries)
        actual = np.asarray(values, dtype=float)
        finite = np.isfinite(expected) & np.isfinite(actual)
        if not np.array_equal(np.isfinite(expected), np.isfinite(actual)):
            return False
        return bool(np.allclose(actual[finite], expected[finite], rtol=1e-5, atol=1e-4))
    except Exception:
        return False
