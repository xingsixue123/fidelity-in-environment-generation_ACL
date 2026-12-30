import numpy as np
from sklearn import linear_model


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
        labels = np.asarray(problem["y"], dtype=float)
        weights = _as_real(solution)
        if data.ndim != 2 or labels.shape != (data.shape[0],) or weights.shape != (data.shape[1],):
            return False
        if not all(np.all(np.isfinite(array)) for array in (data, labels, weights)):
            return False
        count = data.shape[0]
        residual = labels - data @ weights
        objective = float(residual @ residual / (2.0 * count) + 0.1 * np.sum(np.abs(weights)))
        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(data, labels)
        reference_weights = np.asarray(model.coef_, dtype=float)
        reference_residual = labels - data @ reference_weights
        reference = float(reference_residual @ reference_residual / (2.0 * count) + 0.1 * np.sum(np.abs(reference_weights)))
        return bool(objective <= reference + 1e-7 * max(1.0, abs(reference)))
    except Exception:
        return False
