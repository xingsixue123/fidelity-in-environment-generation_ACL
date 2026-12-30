import numpy as np
from sklearn.neighbors import KernelDensity


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        density = _as_real(solution["log_density"])
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or density.shape != (len(queries),):
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)) or np.any(np.isnan(density)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        expected = model.score_samples(queries)
        if not np.array_equal(np.isneginf(density), np.isneginf(expected)):
            return False
        finite = np.isfinite(expected)
        if not np.all(np.isfinite(density[finite])):
            return False
        return bool(np.allclose(density[finite], expected[finite], rtol=1e-7, atol=1e-7))
    except Exception:
        return False
