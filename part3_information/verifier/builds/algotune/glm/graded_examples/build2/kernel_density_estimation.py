import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        bandwidth = float(problem["bandwidth"])
        kernel = problem["kernel"]
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1]:
            return False
        if len(data) == 0 or len(queries) == 0 or not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)):
            return False
        if not np.isfinite(bandwidth) or bandwidth <= 0:
            return False
        fitted = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(data)
        reference = fitted.score_samples(queries)
        answer = np.asarray(solution["log_density"], dtype=float)
        if answer.shape != reference.shape:
            return False
        finite = np.isfinite(reference) & np.isfinite(answer)
        if not np.array_equal(np.isfinite(reference), np.isfinite(answer)):
            return False
        if np.any(finite) and not np.allclose(answer[finite], reference[finite], rtol=2e-4, atol=2e-4):
            return False
        return True
    except Exception:
        return False
