import numpy as np
import sklearn.decomposition


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        x = _array(problem["X"])
        components = _array(solution)
        k = int(problem["n_components"])
        if x.ndim != 2 or components.shape != (k, x.shape[1]):
            return False
        if not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(k), rtol=1e-4, atol=1e-5):
            return False
        centered = x - np.mean(x, axis=0)
        model = sklearn.decomposition.PCA(n_components=k)
        model.fit(centered)
        alignment = np.abs(np.diag(components @ model.components_.T))
        return bool(np.allclose(alignment, 1.0, rtol=1e-4, atol=1e-5))
    except Exception:
        return False
