import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "log_density" not in solution:
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if data.ndim != 2 or queries.ndim != 2 or data.shape[0] == 0:
            return False
        if data.shape[1] != queries.shape[1] or bandwidth <= 0:
            return False
        if not (np.all(np.isfinite(data)) and np.all(np.isfinite(queries))):
            return False

        raw = solution["log_density"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        answer = np.asarray(raw, dtype=float)
        if answer.shape != (queries.shape[0],):
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(data)
        reference = np.asarray(kde.score_samples(queries), dtype=float)
        if reference.shape != answer.shape:
            return False

        for got, want in zip(answer, reference):
            if not np.isfinite(want):
                if np.isfinite(got):
                    return False
            else:
                if not np.isfinite(got):
                    return False
                if abs(float(got) - float(want)) > 1e-6 + 1e-4 * abs(float(want)):
                    return False
        return True
    except Exception:
        return False
