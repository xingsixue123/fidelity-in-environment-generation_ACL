import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not tuple or len(solution) != 2:
            return False
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        raw_values, raw_vectors = solution
        if not isinstance(raw_values, (list, tuple)) and type(raw_values) is not np.ndarray:
            return False
        if type(raw_vectors) is not list or len(raw_vectors) != n or any(type(row) is not list for row in raw_vectors):
            return False
        values_array = np.asarray(raw_values)
        vectors_array = np.asarray(raw_vectors)
        if values_array.shape != (n,) or vectors_array.shape != (n, n):
            return False
        if values_array.dtype.kind not in "biuf" or vectors_array.dtype.kind not in "biuf":
            return False
        values = np.asarray(values_array, dtype=float)
        vectors = np.asarray(vectors_array, dtype=float)
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        if np.any(np.diff(values) > 0.0):
            return False
        expected = np.linalg.eigvalsh(matrix)[::-1]
        if not np.allclose(values, expected, rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        scale = np.linalg.norm(matrix, ord="fro")
        residuals = np.linalg.norm(vectors @ matrix.T - values[:, None] * vectors, axis=1)
        return bool(np.all(residuals <= 1e-6 * max(scale, 1e-12)))
    except Exception:
        return False
