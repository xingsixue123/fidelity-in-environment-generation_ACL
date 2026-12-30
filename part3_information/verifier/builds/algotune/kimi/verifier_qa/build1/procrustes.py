import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "solution" not in solution:
            return False
        a = _array(problem["A"])
        b = _array(problem["B"])
        g = _array(solution["solution"])
        if a.ndim != 2 or a.shape != b.shape or g.shape != a.shape:
            return False
        if not np.all(np.isfinite(g)):
            return False
        n = a.shape[0]
        if not np.allclose(g.T @ g, np.eye(n), rtol=1e-5, atol=1e-5):
            return False
        if not np.allclose(g @ g.T, np.eye(n), rtol=1e-5, atol=1e-5):
            return False
        u, _, vt = np.linalg.svd(b @ a.T)
        reference = u @ vt
        return bool(np.allclose(g, reference, rtol=1e-5, atol=1e-5))
    except Exception:
        return False
