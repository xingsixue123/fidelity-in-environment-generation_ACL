import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or X.shape != (n, n) or not np.isfinite(A).all() or not np.isfinite(X).all():
            return False
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        if np.linalg.eigvalsh(X).min() < -1e-5:
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(A)
        reference = eigenvectors @ np.diag(np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        objective = np.linalg.norm(A - X, "fro") ** 2
        reference_objective = np.linalg.norm(A - reference, "fro") ** 2
        return bool(objective <= reference_objective + 1e-5 * max(1.0, abs(reference_objective)))
    except Exception:
        return False
