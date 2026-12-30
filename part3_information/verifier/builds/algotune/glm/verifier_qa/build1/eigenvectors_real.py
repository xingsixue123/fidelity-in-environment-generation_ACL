import numpy as np


def _matrix(value):
    array = np.asarray(value)
    return np.asarray(array, dtype=float)


def is_solution(problem, solution):
    try:
        if not isinstance(solution, tuple) or len(solution) != 2:
            return False
        eigenvalues, eigenvectors = solution
        A = _matrix(problem)
        n = A.shape[0]
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.isfinite(A).all():
            return False
        if not np.allclose(A, A.T, rtol=1e-10, atol=1e-10):
            return False
        values = np.asarray(eigenvalues, dtype=float)
        vectors = np.asarray(eigenvectors, dtype=float)
        if values.shape != (n,) or vectors.shape != (n, n) or not np.isfinite(values).all() or not np.isfinite(vectors).all():
            return False
        if np.any(np.diff(values) > 0.0):
            return False
        reference = np.linalg.eigvalsh(A)[::-1]
        if not np.allclose(values, reference, rtol=1e-6, atol=1e-8):
            return False
        gram = vectors @ vectors.T
        if not np.allclose(gram, np.eye(n), rtol=1e-6, atol=1e-6):
            return False
        residual = A @ vectors.T - vectors.T * values
        if np.linalg.norm(residual) > 1e-6 * max(1.0, np.linalg.norm(A)):
            return False
        return True
    except Exception:
        return False
