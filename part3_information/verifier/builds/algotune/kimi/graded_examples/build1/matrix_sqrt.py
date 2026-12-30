import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=complex)
        n = matrix.shape[0]
        root = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if matrix.shape != (n, n) or root.shape != (n, n):
            return False
        if not np.all(np.isfinite(root)):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix), initial=0.0)))
        if not np.allclose(root @ root, matrix, rtol=1e-6, atol=1e-8 * scale):
            return False
        expected = scipy.linalg.sqrtm(matrix, disp=False)[0]
        if np.ndim(expected) == 0 or not np.all(np.isfinite(expected)):
            return False
        return bool(np.allclose(root, expected, rtol=1e-6, atol=1e-8 * max(1.0, float(np.max(np.abs(expected), initial=0.0)))))
    except Exception:
        return False
