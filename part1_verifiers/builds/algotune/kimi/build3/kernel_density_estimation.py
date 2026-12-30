import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        candidate = np.asarray(solution["log_density"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or candidate.shape != (len(queries),):
            return False
        if np.any(np.isnan(candidate)) or np.any(np.isposinf(candidate)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        reference = model.score_samples(queries)
        finite = np.isfinite(reference)
        if not np.all(np.isneginf(candidate[~finite])):
            return False
        return bool(np.allclose(candidate[finite], reference[finite], rtol=2e-6, atol=2e-7))
    except Exception:
        return False
