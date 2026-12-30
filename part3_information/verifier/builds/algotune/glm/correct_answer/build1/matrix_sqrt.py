import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        nested = solution.get("sqrtm")
        if not isinstance(nested, dict):
            return False
        matrix = np.asarray(problem["matrix"], dtype=complex)
        root = np.asarray(nested["X"], dtype=complex)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix.real)) or not np.all(np.isfinite(matrix.imag)):
            return False
        if not np.all(np.isfinite(root.real)) or not np.all(np.isfinite(root.imag)):
            return False
        residual = float(np.linalg.norm(root @ root - matrix))
        if residual > 1e-6 * max(1.0, float(np.linalg.norm(matrix))):
            return False
        eigenvalues = np.linalg.eigvals(root)
        return bool(np.all(eigenvalues.real >= -1e-7 * max(1.0, float(np.max(np.abs(eigenvalues))))))
    except Exception:
        return False
