import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["A"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if not np.all(np.isfinite(a)):
            return False
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        x = np.asarray(solution["X"], dtype=float)
        n = a.shape[0]
        if x.shape != (n, n) or not np.all(np.isfinite(x)):
            return False
        scale = max(1.0, float(np.linalg.norm(a, "fro")))
        if np.linalg.norm(x - x.T, "fro") > 1e-6 * scale:
            return False
        x = 0.5 * (x + x.T)
        eigenvalues = np.linalg.eigvalsh(x)
        if np.min(eigenvalues) < -1e-6 * scale:
            return False
        symmetric_a = 0.5 * (a + a.T)
        eigenvalues_a, eigenvectors_a = np.linalg.eigh(symmetric_a)
        reference = (eigenvectors_a * np.maximum(eigenvalues_a, 0.0)) @ eigenvectors_a.T
        value = float(np.linalg.norm(a - x, "fro"))
        optimum = float(np.linalg.norm(a - reference, "fro"))
        return value <= optimum * (1.0 + 1e-6) + 1e-7 * scale
    except Exception:
        return False
