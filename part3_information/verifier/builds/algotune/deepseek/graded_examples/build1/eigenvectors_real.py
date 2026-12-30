"""Validator for the real symmetric eigen-decomposition task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        eigenvalues = np.asarray(solution[0])
        eigenvectors = np.asarray(solution[1])
        if np.iscomplexobj(eigenvalues) or np.iscomplexobj(eigenvectors):
            if np.max(np.abs(np.imag(eigenvalues))) > 1e-9:
                return False
            if np.max(np.abs(np.imag(eigenvectors))) > 1e-9:
                return False
            eigenvalues = np.real(eigenvalues)
            eigenvectors = np.real(eigenvectors)
        eigenvalues = np.asarray(eigenvalues, dtype=float)
        eigenvectors = np.asarray(eigenvectors, dtype=float)
        if eigenvalues.shape != (n,) or eigenvectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(eigenvalues)) or not np.all(np.isfinite(eigenvectors)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord=2)))
        tol = 1e-6 * scale

        # Eigenvalues must be in descending order.
        if np.any(eigenvalues[:-1] < eigenvalues[1:] - tol):
            return False

        # Rows of the eigenvector matrix must be orthonormal.
        gram = eigenvectors @ eigenvectors.T
        if np.max(np.abs(gram - np.eye(n))) > 1e-6:
            return False

        # Every row must be an eigenvector paired with the matching eigenvalue.
        residual = eigenvectors @ A.T - eigenvalues[:, None] * eigenvectors
        if float(np.max(np.linalg.norm(residual, axis=1))) > tol:
            return False
        return True
    except Exception:
        return False
