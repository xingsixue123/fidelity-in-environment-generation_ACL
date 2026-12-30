import numpy as np


def _complex_array(values):
    if isinstance(values, str):
        return np.asarray([[complex(values)]])
    array = np.asarray(values, dtype=complex)
    if array.dtype == object:
        return np.asarray([[complex(value) for value in row] for row in values], dtype=complex)
    return array


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict):
            return False
        A = _complex_array(problem["matrix"])
        X = _complex_array(solution["sqrtm"].get("X"))
        if A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape:
            return False
        if not np.all(np.isfinite(A.real)) or not np.all(np.isfinite(A.imag)):
            return False
        if not np.all(np.isfinite(X.real)) or not np.all(np.isfinite(X.imag)):
            return False
        product = X @ X
        tolerance = 1e-6 * (1.0 + max(np.linalg.norm(A), np.linalg.norm(product)))
        if np.linalg.norm(product - A) > tolerance:
            return False
        eigenvalues = np.linalg.eigvals(X)
        if np.min(eigenvalues.real) < -1e-7 * (1.0 + np.max(np.abs(eigenvalues))):
            return False
        return True
    except Exception:
        return False
