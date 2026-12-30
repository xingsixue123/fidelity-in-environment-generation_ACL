import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "X" not in solution:
            return False
        matrix = np.asarray(problem["A"], dtype=float)
        raw = solution["X"]
        if not isinstance(raw, (list, tuple)) and type(raw) is not np.ndarray:
            return False
        candidate_array = np.asarray(raw)
        if candidate_array.dtype.kind not in "biuf" or candidate_array.shape != matrix.shape:
            return False
        candidate = np.asarray(candidate_array, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(candidate)):
            return False
        if not np.allclose(candidate, candidate.T, rtol=1e-5, atol=1e-8):
            return False
        symmetric = (candidate + candidate.T) * 0.5
        if np.min(np.linalg.eigvalsh(symmetric)) < -1e-5:
            return False
        values, vectors = np.linalg.eigh(matrix)
        reference = (vectors * np.maximum(values, 0.0)) @ vectors.T
        objective = float(np.sum((matrix - symmetric) ** 2))
        reference_objective = float(np.sum((matrix - reference) ** 2))
        return bool(np.isfinite(objective) and objective <= reference_objective + 1e-5 * abs(reference_objective) + 1e-12)
    except Exception:
        return False
