from numbers import Real

import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "log_density" not in solution:
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        bandwidth = problem["bandwidth"]
        if data.ndim != 2 or queries.ndim != 2 or data.shape[0] == 0:
            return False
        if data.shape[1] != queries.shape[1] or not isinstance(bandwidth, Real) or bandwidth <= 0:
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(bandwidth))
        model.fit(data)
        reference = model.score_samples(queries)
        raw = solution["log_density"]
        if type(raw) is not np.ndarray and not isinstance(raw, (list, tuple)):
            return False
        answer = np.asarray(raw, dtype=float)
        if answer.shape != reference.shape:
            return False
        finite_reference = np.isfinite(reference)
        if not np.array_equal(np.isfinite(answer), finite_reference):
            return False
        return bool(np.allclose(answer[finite_reference], reference[finite_reference], rtol=1e-4, atol=1e-6))
    except Exception:
        return False
