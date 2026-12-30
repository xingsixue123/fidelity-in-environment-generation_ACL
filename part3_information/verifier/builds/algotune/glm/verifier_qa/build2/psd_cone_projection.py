import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or not is_matrix(solution.get("X")):
            return False
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        if A.ndim != 2 or A.shape != X.shape or A.shape[0] != A.shape[1]:
            return False
        if not np.all(np.isfinite(X)) or not np.allclose(X, X.T, rtol=1e-5, atol=1e-8) or np.min(np.linalg.eigvalsh((X + X.T) / 2)) < -1e-5:
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(A)
        reference = (eigenvectors * np.maximum(eigenvalues, 0)) @ eigenvectors.T
        objective = float(np.linalg.norm(A - X) ** 2)
        reference_objective = float(np.linalg.norm(A - reference) ** 2)
        return objective <= reference_objective * 1.00001 + 1e-8
    except Exception:
        return False
