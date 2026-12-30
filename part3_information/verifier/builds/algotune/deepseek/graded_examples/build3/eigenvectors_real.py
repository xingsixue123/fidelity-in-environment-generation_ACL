import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        evals_raw, evecs_raw = solution
        evals = np.asarray(evals_raw, dtype=float)
        if evals.shape != (n,):
            return False
        if not np.all(np.isfinite(evals)):
            return False
        V = np.asarray(evecs_raw, dtype=float)
        if V.shape != (n, n):
            return False
        if not np.all(np.isfinite(V)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, 2)))
        tol = 1e-6 * scale

        # Eigenvalues must be non-increasing.
        if np.any(np.diff(evals) > 1e-8 * np.maximum(1.0, np.abs(evals[:-1]))):
            return False

        # Rows of V are the eigenvectors; they must be orthonormal.
        gram = V @ V.T
        if np.max(np.abs(gram - np.eye(n))) > 1e-6:
            return False

        # Each returned pair must be an eigenpair.
        resid = A @ V.T - V.T * evals[None, :]
        if np.max(np.linalg.norm(resid, axis=0)) > tol:
            return False
        return True
    except Exception:
        return False
