import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "log_density" not in solution:
            return False
        raw = solution["log_density"]
        if not isinstance(raw, (list, tuple)) and type(raw) is not np.ndarray:
            return False
        array = np.asarray(raw)
        if array.ndim != 1 or array.dtype.kind not in "biuf":
            return False
        candidate = np.asarray(array, dtype=float)
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        reference = np.asarray([], dtype=float) if queries.shape[0] == 0 else model.score_samples(queries)
        if candidate.shape != reference.shape:
            return False
        reference_nonfinite = ~np.isfinite(reference)
        if not np.array_equal(~np.isfinite(candidate), reference_nonfinite):
            return False
        finite = ~reference_nonfinite
        return bool(np.all(np.abs(candidate[finite] - reference[finite]) <= 1e-6 + 1e-4 * np.abs(reference[finite])))
    except Exception:
        return False
