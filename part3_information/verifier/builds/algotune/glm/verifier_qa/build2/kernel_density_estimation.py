import numpy as np
from _validator_common import is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        from sklearn.neighbors import KernelDensity
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or data.shape[0] == 0:
            return False
        result = solution.get("log_density")
        if not is_vector(result, queries.shape[0]):
            return False
        result = np.asarray(result, dtype=float)
        kde = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        kde.fit(data)
        reference = kde.score_samples(queries)
        finite_reference = np.isfinite(reference)
        finite_answer = np.isfinite(result)
        if not np.array_equal(finite_reference, finite_answer):
            return False
        return bool(np.all(np.abs(result[finite_reference] - reference[finite_reference]) <= 1e-6 + 1e-4 * np.abs(reference[finite_reference])))
    except Exception:
        return False
