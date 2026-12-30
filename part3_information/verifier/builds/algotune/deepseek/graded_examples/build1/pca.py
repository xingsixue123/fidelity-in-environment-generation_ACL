"""Validator for the PCA task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        if X.ndim != 2:
            return False
        n_samples, n_features = X.shape
        k = int(problem["n_components"])
        if k < 0 or k > min(n_samples, n_features):
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (k, n_features):
            return False
        if not np.all(np.isfinite(V)):
            return False

        Xc = X - np.mean(X, axis=0, keepdims=True)
        C = Xc.T @ Xc

        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-6:
            return False
        if k == 0:
            return True

        captured = np.einsum("ij,jk,ik->i", V, C, V)
        evals = np.linalg.eigvalsh(C)[::-1]
        scale = max(1.0, float(evals[0]))
        tol = 1e-5 * scale

        # Components must be ordered by decreasing explained variance.
        if np.any(captured[:-1] < captured[1:] - tol):
            return False
        # Each component must capture the corresponding top eigenvalue.
        if np.max(np.abs(captured - evals[:k])) > tol:
            return False
        return True
    except Exception:
        return False
