import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or projection.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(projection)):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix), initial=0.0)))
        if not np.allclose(projection, projection.T, rtol=1e-6, atol=1e-4 * scale):
            return False
        symmetric = 0.5 * (projection + projection.T)
        if float(np.min(np.linalg.eigvalsh(symmetric), initial=0.0)) < -1e-4 * scale:
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(matrix)
        expected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        error = float(np.linalg.norm(projection - expected, ord="fro"))
        reference_norm = max(1.0, float(np.linalg.norm(expected, ord="fro")))
        return bool(error <= 1e-6 * reference_norm + 1e-8)
    except BaseException:
        return False
