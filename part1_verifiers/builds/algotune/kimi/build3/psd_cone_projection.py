import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or projection.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(projection)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        if not np.allclose(projection, projection.T, rtol=1e-7, atol=1e-8 * scale):
            return False
        if float(np.min(np.linalg.eigvalsh((projection + projection.T) / 2), initial=0.0)) < -2e-7 * scale:
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(matrix)
        reference = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        return bool(np.allclose(projection, reference, rtol=2e-6, atol=2e-7 * scale))
    except Exception:
        return False
