import numpy as np
import scipy.linalg


def _complex_array(value):
    array = np.asarray(value)
    if array.dtype.kind in "SU":
        array = np.vectorize(complex)(array)
    return np.asarray(array, dtype=complex)


def is_solution(problem, solution) -> bool:
    try:
        matrix = _complex_array(problem["matrix"])
        root = _complex_array(solution["sqrtm"]["X"])
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(root)):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix))) if matrix.size else 1.0)
        if not np.allclose(root @ root, matrix, rtol=1e-7, atol=1e-8 * scale):
            return False
        expected, error = scipy.linalg.sqrtm(matrix, disp=False)
        if not np.all(np.isfinite(expected)) or not np.isfinite(error):
            return False
        root_scale = max(1.0, float(np.max(np.abs(expected))) if expected.size else 1.0)
        return bool(np.allclose(root, expected, rtol=1e-6, atol=1e-7 * root_scale))
    except Exception:
        return False
