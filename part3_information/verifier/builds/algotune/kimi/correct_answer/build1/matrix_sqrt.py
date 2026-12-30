import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        X = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        n = A.shape[0]
        if A.shape != (n, n) or X.shape != (n, n):
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(X))):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))
        if not np.allclose(X @ X, A, rtol=3e-6, atol=3e-7 * scale):
            return False
        result = scipy.linalg.sqrtm(A, disp=False)
        expected = result[0] if isinstance(result, tuple) else result
        expected = np.asarray(expected, dtype=complex)
        xscale = max(1.0, float(np.linalg.norm(expected)))
        return bool(np.allclose(X, expected, rtol=3e-6, atol=3e-7 * xscale))
    except Exception:
        return False
