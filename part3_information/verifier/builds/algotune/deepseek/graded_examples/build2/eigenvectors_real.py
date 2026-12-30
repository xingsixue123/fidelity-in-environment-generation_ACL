import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals = np.asarray(solution[0], dtype=float).reshape(-1)
        vecs = np.asarray(solution[1], dtype=float)
        if vals.shape != (n,) or vecs.shape != (n, n):
            return False
        if not (np.all(np.isfinite(vals)) and np.all(np.isfinite(vecs))):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord='fro')))
        # Descending eigenvalues.
        if np.any(vals[:-1] - vals[1:] < -1e-8 * scale):
            return False

        # The rows of `vecs` are the eigenvectors corresponding to vals.
        gram = vecs @ vecs.T
        if not np.allclose(gram, np.eye(n), rtol=1e-6, atol=1e-7):
            return False

        # Each row must be an eigenvector and the whole decomposition must be exact.
        residual = A @ vecs.T - vecs.T * vals[None, :]
        if not np.allclose(residual, 0.0, rtol=0.0, atol=1e-6 * scale):
            return False
        if not np.allclose(vecs.T @ np.diag(vals) @ vecs, A, rtol=1e-6, atol=1e-7 * scale):
            return False
        return True
    except Exception:
        return False
