"""Validator for the PCA / top principal subspace task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        r = int(problem["n_components"])
        if X.ndim != 2 or r < 1:
            return False
        m, n = X.shape
        V = np.asarray(solution, dtype=float)
        if V.shape != (r, n) or not np.all(np.isfinite(V)):
            return False
        if r > min(m, n):
            return False

        # Rows of V must be orthonormal.
        gram = V @ V.T
        if np.max(np.abs(gram - np.eye(r))) > 1e-6 * max(1.0, r):
            return False

        Xc = X - X.mean(axis=0, keepdims=True)
        # Reconstruction/explained energy in the chosen subspace.
        energy = float(np.sum((Xc @ V.T) ** 2))
        singular = np.linalg.svd(Xc, compute_uv=False)
        optimal = float(np.sum(singular[:r] ** 2))

        tol = 1e-5 * max(1.0, abs(optimal))
        # An orthonormal V can never exceed the top-r subspace energy.
        return abs(energy - optimal) <= tol
    except Exception:
        return False
