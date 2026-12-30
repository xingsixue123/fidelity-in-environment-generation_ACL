"""Validator for the PSD-cone projection task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        X = np.asarray(solution["X"], dtype=float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))

        # The answer must be symmetric PSD.
        if np.linalg.norm(X - X.T) > 1e-6 * scale:
            return False
        eigvals = np.linalg.eigvalsh((X + X.T) / 2.0)
        if np.min(eigvals) < -1e-6 * scale:
            return False

        # Unique projection: sum_i max(lambda_i, 0) u_i u_i^T.
        vals, vecs = np.linalg.eigh((A + A.T) / 2.0)
        vals = np.maximum(vals, 0.0)
        Xref = (vecs * vals) @ vecs.T
        if np.linalg.norm(X - Xref) > 1e-5 * scale:
            return False
        return True
    except Exception:
        return False
