import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=np.complex128)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]

        root = np.asarray(solution["sqrtm"]["X"], dtype=np.complex128)
        if root.shape != (n, n) or not np.all(np.isfinite(root)):
            return False

        scale = max(1.0, float(np.linalg.norm(matrix)))
        if np.linalg.norm(root @ root - matrix) > 1e-5 * scale:
            return False

        eigenvalues = np.linalg.eigvals(root)
        eigscale = max(1.0, float(np.max(np.abs(eigenvalues))))
        if float(np.min(eigenvalues.real)) < -1e-6 * eigscale:
            return False
        return True
    except Exception:
        return False
