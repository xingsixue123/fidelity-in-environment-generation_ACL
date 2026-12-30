import numbers

import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or data.shape[0] == 0:
            return False
        answer_values = solution["log_density"]
        if isinstance(answer_values, np.ndarray):
            answer_values = answer_values.tolist()
        if not isinstance(answer_values, list) or len(answer_values) != len(queries):
            return False
        answer = np.asarray(answer_values, dtype=float)
        if answer.shape != (len(queries),):
            return False
        kernel = problem["kernel"]
        bandwidth = problem["bandwidth"]
        if not isinstance(kernel, str) or not isinstance(bandwidth, numbers.Real) or bandwidth <= 0:
            return False
        model = KernelDensity(kernel=kernel, bandwidth=float(bandwidth))
        model.fit(data)
        reference = model.score_samples(queries)
        finite_answer = np.isfinite(answer)
        finite_reference = np.isfinite(reference)
        if not np.array_equal(finite_answer, finite_reference):
            return False
        return bool(np.all(np.abs(answer[finite_reference] - reference[finite_reference]) <= 1e-6 + 1e-4 * np.abs(reference[finite_reference])))
    except Exception:
        return False
