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
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        values = _as_real(solution[0])
        vectors = _as_real(solution[1])
        n = matrix.shape[0]
        if values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if np.any(np.diff(values) > 1e-9 * scale):
            return False
        orthogonality = np.linalg.norm(vectors @ vectors.T - np.eye(n), ord="fro")
        residuals = matrix @ vectors.T - vectors.T * values[None, :]
        residual = np.linalg.norm(residuals, ord="fro")
        return bool(orthogonality <= 1e-7 * max(1.0, np.sqrt(n)) and residual <= 1e-7 * scale)
    except Exception:
        return False
