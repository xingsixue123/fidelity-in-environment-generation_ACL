import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=complex)
        root = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(root)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        reconstruction = np.linalg.norm(root @ root - matrix, ord="fro")
        if reconstruction > 1e-7 * scale:
            return False
        eigenvalues = np.linalg.eigvals(root)
        root_scale = max(1.0, float(np.max(np.abs(eigenvalues), initial=0.0)))
        tolerance = 1e-9 * root_scale
        if np.any(np.real(eigenvalues) < -tolerance):
            return False
        boundary = np.real(eigenvalues) <= tolerance
        return bool(np.all(np.imag(eigenvalues[boundary]) >= -tolerance))
    except Exception:
        return False
