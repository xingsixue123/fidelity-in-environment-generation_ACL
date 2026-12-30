import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or "A" not in problem:
            return False
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        a = np.asarray(problem["A"], dtype=float)
        x = np.asarray(solution["X"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if x.shape != a.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(x))):
            return False
        if not np.allclose(x, x.T, rtol=1e-5, atol=1e-8):
            return False
        if np.any(np.linalg.eigvalsh((x + x.T) / 2.0) < -1e-5):
            return False

        symmetric_a = (a + a.T) / 2.0
        values, vectors = np.linalg.eigh(symmetric_a)
        reference = (vectors * np.maximum(values, 0.0)) @ vectors.T
        candidate_obj = float(np.sum((x - a) ** 2))
        reference_obj = float(np.sum((reference - a) ** 2))
        return bool(abs(candidate_obj - reference_obj) <= 1e-8 + 1e-5 * abs(reference_obj))
    except Exception:
        return False
