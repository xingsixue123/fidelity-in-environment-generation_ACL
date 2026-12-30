import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        submitted = np.asarray(solution["log_density"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or data.shape[0] == 0 or data.shape[1] != queries.shape[1]:
            return False
        if submitted.shape != (queries.shape[0],):
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        expected = model.fit(data).score_samples(queries)
        if np.any(np.isnan(submitted)) or np.any(np.isposinf(submitted)):
            return False
        close = np.isclose(submitted, expected, rtol=1e-6, atol=1e-8)
        both_negative_infinity = np.isneginf(submitted) & np.isneginf(expected)
        return bool(np.all(close | both_negative_infinity))
    except Exception:
        return False
