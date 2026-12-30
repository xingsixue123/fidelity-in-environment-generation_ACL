import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] == 0:
            return False
        if not np.all(np.isfinite(matrix)):
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False

        n = matrix.shape[0]
        raw_values, raw_vectors = solution
        values_complex = np.asarray(raw_values, dtype=complex)
        if values_complex.shape != (n,) or not np.all(np.isfinite(values_complex)):
            return False
        if np.max(np.abs(values_complex.imag)) > 1e-12:
            return False
        values = values_complex.real.astype(float)

        vectors = np.asarray(raw_vectors, dtype=float)
        if vectors.shape != (n, n) or not np.all(np.isfinite(vectors)):
            return False

        scale = max(1.0, float(np.max(np.abs(values))))
        if np.any(np.diff(values) > 1e-8 * scale):
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=0.0, atol=1e-6):
            return False

        norm_a = float(np.linalg.norm(matrix, ord="fro"))
        denom = max(norm_a, 1e-12)
        for i in range(n):
            residual = matrix @ vectors[i] - values[i] * vectors[i]
            if float(np.linalg.norm(residual)) > 1e-6 * denom + 1e-12:
                return False
        return True
    except Exception:
        return False
