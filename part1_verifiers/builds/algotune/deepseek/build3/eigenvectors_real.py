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

        evals = np.asarray(solution[0], dtype=float)
        V = np.asarray(solution[1], dtype=float)
        if evals.shape != (n,) or V.shape != (n, n):
            return False
        if not np.all(np.isfinite(evals)) or not np.all(np.isfinite(V)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord=2)))

        # Eigenvalues sorted in descending order.
        if np.any(np.diff(evals) > 1e-6 * scale):
            return False

        # Rows of V are the eigenvectors; they must be orthonormal.
        gram = V @ V.T
        if np.max(np.abs(gram - np.eye(n))) > 1e-6 * max(1.0, n):
            return False

        # Eigen-equations A v_i = lambda_i v_i.
        for i in range(n):
            residual = A @ V[i] - evals[i] * V[i]
            if np.linalg.norm(residual) > 1e-6 * (scale + abs(evals[i])) * max(1.0, n ** 0.5):
                return False

        # Ensure eigenvalues really are the spectrum (orthonormal complete set
        # plus eigen-equations already implies this, but check reconstruction).
        recon = V.T @ np.diag(evals) @ V
        if np.linalg.norm(recon - A) > 1e-5 * max(1.0, np.linalg.norm(A)):
            return False
        return True
    except Exception:
        return False
