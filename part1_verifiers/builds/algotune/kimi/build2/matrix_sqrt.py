import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=complex)
        root = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(root)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix)))
        if not np.allclose(root @ root, matrix, rtol=1e-6, atol=1e-7 * scale):
            return False
        eigenvalues = np.linalg.eigvals(root)
        root_scale = max(1.0, float(np.linalg.norm(root)))
        if np.any(eigenvalues.real < -1e-7 * root_scale):
            return False
        expected, _ = scipy.linalg.sqrtm(matrix, disp=False)
        return bool(np.allclose(root, expected, rtol=1e-5, atol=1e-7 * root_scale))
    except BaseException:
        return False
