import numpy as np


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        factors = solution["LU"]
        permutation = _as_real(factors["P"])
        lower = _as_real(factors["L"])
        upper = _as_real(factors["U"])
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        if permutation.shape != (n, n) or lower.shape != (n, n) or upper.shape != (n, n):
            return False
        arrays = (matrix, permutation, lower, upper)
        if not all(np.all(np.isfinite(array)) for array in arrays):
            return False
        tolerance = 1e-8 * max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        if not np.allclose(permutation @ permutation.T, np.eye(n), rtol=0.0, atol=1e-9):
            return False
        if not np.all((np.abs(permutation) <= 1e-9) | (np.abs(permutation - 1.0) <= 1e-9)):
            return False
        if np.count_nonzero(np.abs(permutation) > 0.5, axis=0).tolist() != [1] * n:
            return False
        if np.count_nonzero(np.abs(permutation) > 0.5, axis=1).tolist() != [1] * n:
            return False
        if not np.allclose(np.diag(lower), np.ones(n), rtol=0.0, atol=1e-9):
            return False
        if np.any(np.abs(np.triu(lower, 1)) > 1e-9) or np.any(np.abs(np.tril(upper, -1)) > 1e-9):
            return False
        error = np.linalg.norm(matrix - permutation @ lower @ upper, ord="fro")
        return bool(error <= tolerance)
    except Exception:
        return False
