import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution["sqrtm"], dict):
            return False
        matrix_raw = problem["matrix"]
        result_raw = solution["sqrtm"]["X"]
        if isinstance(matrix_raw, (list, tuple)):
            matrix_raw = [[complex(value) for value in row] for row in matrix_raw]
        if isinstance(result_raw, (list, tuple)):
            result_raw = [[complex(value) for value in row] for row in result_raw]
        matrix = np.asarray(matrix_raw, dtype=complex)
        result = np.asarray(result_raw, dtype=complex)
        n = matrix.shape[0]
        if matrix.shape != (n, n) or result.shape != (n, n):
            return False
        if not np.all(np.isfinite(result)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if np.max(np.abs(result @ result - matrix), initial=0.0) > 1e-6 * scale:
            return False
        expected = scipy.linalg.sqrtm(matrix, disp=False)[0]
        if not np.all(np.isfinite(expected)):
            return False
        result_scale = max(1.0, float(np.linalg.norm(expected, ord="fro")))
        return bool(np.allclose(result, expected, rtol=2e-5, atol=2e-6 * result_scale))
    except Exception:
        return False
