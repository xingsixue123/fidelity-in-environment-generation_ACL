import numpy as np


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
        data = np.asarray(problem["X"], dtype=float)
        components = _as_real(solution)
        count = int(problem["n_components"])
        if data.ndim != 2 or components.shape != (count, data.shape[1]):
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(components)):
            return False
        if np.linalg.norm(components @ components.T - np.eye(count), ord="fro") > 1e-7 * max(1.0, np.sqrt(count)):
            return False
        centered = data - np.mean(data, axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimum = float(np.sum(singular_values[:count] ** 2))
        captured = float(np.sum((centered @ components.T) ** 2))
        total_variance = float(np.sum(singular_values ** 2))
        tolerance = 1e-8 * max(optimum, 1e-12 * total_variance, np.finfo(float).tiny)
        return bool(captured >= optimum - tolerance)
    except Exception:
        return False
