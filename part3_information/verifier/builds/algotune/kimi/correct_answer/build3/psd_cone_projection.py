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
        matrix = np.asarray(problem["A"], dtype=float)
        projected = _as_real(solution["X"])
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or projected.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(projected)):
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(matrix)
        expected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        scale = max(1.0, float(np.linalg.norm(expected, ord="fro")))
        symmetric = np.linalg.norm(projected - projected.T, ord="fro") <= 1e-8 * scale
        return bool(symmetric and np.linalg.norm(projected - expected, ord="fro") <= 1e-7 * scale)
    except Exception:
        return False
