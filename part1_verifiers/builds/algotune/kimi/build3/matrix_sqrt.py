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
        reference, _ = scipy.linalg.sqrtm(matrix, disp=False)
        reference = np.asarray(reference, dtype=complex)
        if reference.shape != matrix.shape or not np.all(np.isfinite(reference)):
            return False
        scale = max(1.0, float(np.linalg.norm(reference)))
        if not np.allclose(root, reference, rtol=2e-5, atol=2e-7 * scale):
            return False
        residual = float(np.linalg.norm(root @ root - matrix))
        return bool(residual <= 2e-6 * max(1.0, float(np.linalg.norm(matrix))))
    except Exception:
        return False
