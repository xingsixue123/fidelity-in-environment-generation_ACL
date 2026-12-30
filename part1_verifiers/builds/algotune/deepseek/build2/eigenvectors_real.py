import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"] if isinstance(problem, dict) else problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, (tuple, list, np.ndarray)) or len(solution) != 2:
            return False
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        n = A.shape[0]
        if values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False

        expected = np.linalg.eigvalsh(A)[::-1]
        value_scale = max(1.0, float(np.max(np.abs(expected))) if n else 1.0)
        if not np.allclose(values, expected, rtol=1e-6, atol=1e-7 * value_scale):
            return False
        if n > 1 and np.any(values[:-1] < values[1:] - 1e-7 * value_scale):
            return False

        if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=1e-6, atol=1e-6):
            return False
        residual = A @ vectors.T - vectors.T * values[None, :]
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")), float(np.max(np.abs(values))) if n else 1.0)
        row_errors = np.linalg.norm(residual, axis=0)
        return bool(np.all(row_errors <= 2e-6 * scale))
    except Exception:
        return False
