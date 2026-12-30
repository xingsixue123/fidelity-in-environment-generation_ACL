import numpy as np


def _array(value, shape):
    if not isinstance(value, (list, tuple)) and type(value) is not np.ndarray:
        return None
    array = np.asarray(value)
    if array.shape != shape or array.dtype.kind not in "biuf":
        return None
    array = np.asarray(array, dtype=float)
    return array if np.all(np.isfinite(array)) else None


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or not all(key in solution for key in ("U", "S", "V")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        n, m = matrix.shape
        k = int(problem["n_components"])
        U = _array(solution["U"], (n, k))
        S = _array(solution["S"], (k,))
        V = _array(solution["V"], (m, k))
        if U is None or S is None or V is None or k < 1 or k > min(n, m):
            return False
        if np.any(S < 0.0) or np.any(np.diff(S) > 0.0):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=0.0, atol=1e-5):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=0.0, atol=1e-5):
            return False
        multiplier = {"ill_conditioned": 2.0, "sparse": 1.5, "low_rank": 0.8}.get(problem.get("matrix_type"), 1.0)
        tolerance = 0.5 * multiplier * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / min(n, m)))
        tolerance = min(0.9, tolerance)
        error = np.linalg.norm(matrix - (U * S) @ V.T, ord="fro") / max(1.0, np.linalg.norm(matrix, ord="fro"))
        return bool(error <= tolerance)
    except Exception:
        return False
