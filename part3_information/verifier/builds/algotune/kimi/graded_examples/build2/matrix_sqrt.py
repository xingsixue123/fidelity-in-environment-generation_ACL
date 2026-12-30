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
        expected, residual = scipy.linalg.sqrtm(matrix, disp=False)
        if not np.all(np.isfinite(expected)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if not np.allclose(root, expected, rtol=2e-6, atol=2e-7 * scale):
            return False
        return True
    except BaseException:
        return False
