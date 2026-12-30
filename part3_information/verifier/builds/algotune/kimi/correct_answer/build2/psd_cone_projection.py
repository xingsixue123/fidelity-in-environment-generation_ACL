import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or np.iscomplexobj(solution["X"]):
            return False
        matrix = np.asarray(problem["A"], dtype=float)
        result = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or result.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(result)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if np.max(np.abs(result - result.T), initial=0.0) > 1e-7 * scale:
            return False
        values, vectors = np.linalg.eigh(matrix)
        expected = (vectors * np.maximum(values, 0.0)) @ vectors.T
        if not np.allclose(result, expected, rtol=1e-6, atol=1e-7 * scale):
            return False
        minimum = float(np.linalg.eigvalsh(0.5 * (result + result.T))[0])
        return minimum >= -1e-7 * scale
    except Exception:
        return False
