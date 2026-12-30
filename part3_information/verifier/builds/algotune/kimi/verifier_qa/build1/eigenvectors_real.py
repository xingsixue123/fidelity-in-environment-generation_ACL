import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) or len(solution) != 2:
            return False
        matrix = _array(problem)
        values = _array(solution[0])
        vectors = _array(solution[1])
        n = matrix.shape[0]
        if matrix.shape != (n, n) or values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        if np.any(np.diff(values) > 0):
            return False
        scale = max(float(np.linalg.norm(matrix, "fro")), 1e-300)
        for i in range(n):
            vector = vectors[i]
            if abs(float(np.linalg.norm(vector)) - 1.0) > 1e-6:
                return False
            residual = matrix @ vector - values[i] * vector
            if float(np.linalg.norm(residual)) / scale > 1e-6:
                return False
        gram = vectors @ vectors.T
        return bool(np.allclose(gram, np.eye(n), rtol=0.0, atol=1e-6))
    except Exception:
        return False
