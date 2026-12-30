import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "X" not in solution:
            return False
        a = _array(problem["A"])
        x = _array(solution["X"])
        if a.ndim != 2 or a.shape[0] != a.shape[1] or x.shape != a.shape:
            return False
        if not np.all(np.isfinite(x)) or not np.allclose(x, x.T, rtol=1e-5, atol=1e-8):
            return False
        symmetric_x = (x + x.T) / 2.0
        if float(np.min(np.linalg.eigvalsh(symmetric_x))) < -1e-5:
            return False
        values, vectors = np.linalg.eigh(a)
        reference = (vectors * np.maximum(values, 0.0)) @ vectors.T
        objective = float(np.linalg.norm(a - symmetric_x, "fro") ** 2)
        reference_objective = float(np.linalg.norm(a - reference, "fro") ** 2)
        return bool(np.isclose(objective, reference_objective, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
