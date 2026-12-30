import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        matrix = np.asarray(problem, dtype=float)
        values_raw, vectors_raw = solution
        if np.iscomplexobj(values_raw) or np.iscomplexobj(vectors_raw):
            return False
        values = np.asarray(values_raw, dtype=float)
        vectors = np.asarray(vectors_raw, dtype=float)
        n = matrix.shape[0]
        if matrix.shape != (n, n) or values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        expected = np.linalg.eigvalsh(matrix)[::-1]
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if not np.allclose(values, expected, rtol=1e-6, atol=1e-7 * scale):
            return False
        if np.any(np.diff(values) > 1e-7 * scale):
            return False
        orthogonality = vectors @ vectors.T - np.eye(n)
        if np.max(np.abs(orthogonality), initial=0.0) > 1e-6:
            return False
        residual = vectors @ matrix - values[:, None] * vectors
        return bool(np.max(np.abs(residual), initial=0.0) <= 1e-6 * scale)
    except Exception:
        return False
